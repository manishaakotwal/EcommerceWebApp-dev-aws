const API_BASE_URL = (
	import.meta.env.VITE_API_BASE_URL ??
	(import.meta.env.PROD ? "" : "http://127.0.0.1:8001")
).replace(/\/$/, "");
export const MAX_PRODUCT_IMAGE_SIZE = 5 * 1024 * 1024;
const PRODUCT_IMAGE_TYPES = new Set(["image/jpeg", "image/png", "image/webp", "image/avif"]);

const productImage = (product) => {
	const imageByCategory = {
		"Camp Kitchen": "https://images.unsplash.com/photo-1514228742587-6b1558fcca3d?auto=format&fit=crop&w=1100&q=85",
		Packs: "https://images.unsplash.com/photo-1553062407-98eeb64c6a62?auto=format&fit=crop&w=1100&q=85",
		Clothing: "https://images.unsplash.com/photo-1586350977771-b3b0abd50c82?auto=format&fit=crop&w=1100&q=85",
	};
	return imageByCategory[product.category] || "https://images.unsplash.com/photo-1526481280695-3c687fd643ed?auto=format&fit=crop&w=1100&q=85";
};

const normalizeProduct = (product) => ({
	...product,
	slug: product.name.toLowerCase().replace(/[^a-z0-9]+/g, "-").replace(/(^-|-$)/g, ""),
	price: Number(product.price),
	stock: product.stock,
	detail: product.description || "A considered everyday essential for time outside.",
	image: product.image_url ? new URL(product.image_url, API_BASE_URL || window.location.origin).href : productImage(product),
	fallbackImage: productImage(product),
	hasStoredImage: Boolean(product.image_url),
	imageAlt: product.name,
	specs: [["Category", product.category]],
});

export function validateProductImage(file) {
	if (!file) return "Choose an image file.";
	if (!PRODUCT_IMAGE_TYPES.has(file.type)) return "Choose a JPEG, PNG, WebP, or AVIF image.";
	if (file.size < 1) return "The selected image is empty.";
	if (file.size > MAX_PRODUCT_IMAGE_SIZE) return "Image must be 5 MB or smaller.";
	return null;
}

function uploadToS3(uploadUrl, file, onProgress) {
	return new Promise((resolve, reject) => {
		const xhr = new XMLHttpRequest();
		xhr.open("PUT", uploadUrl);
		xhr.withCredentials = false;
		xhr.setRequestHeader("Content-Type", file.type);
		xhr.upload.addEventListener("progress", (event) => {
			if (event.lengthComputable) onProgress(Math.round((event.loaded / event.total) * 100));
		});
		xhr.addEventListener("load", () => {
			if (xhr.status >= 200 && xhr.status < 300) resolve();
			else reject(new Error(`Image upload failed (${xhr.status}).`));
		});
		xhr.addEventListener("error", () => reject(new Error("Could not reach image storage. Check the S3 bucket CORS settings.")));
		xhr.addEventListener("abort", () => reject(new Error("Image upload was cancelled.")));
		xhr.send(file);
	});
}

async function request(path, options = {}) {
	const response = await fetch(`${API_BASE_URL}${path}`, {
		...options,
		credentials: "include",
		headers: { "Content-Type": "application/json", ...options.headers },
	});
	if (!response.ok) {
		const body = await response.json().catch(() => ({}));
		const detail = Array.isArray(body.detail)
			? body.detail.map((item) => {
				const field = item.loc?.at(-1);
				if (field === "email") return "Email must be a valid address.";
				if (field === "password") return "Password must be 8 to 128 characters.";
				return item.msg;
			}).filter(Boolean).join(" ")
			: body.detail;
		throw new Error(detail || `Request failed (${response.status})`);
	}
	return response.status === 204 ? null : response.json();
}

export const client = {
	async restoreSession() {
		const result = await request("/api/v1/auth/me");
		localStorage.setItem("fieldnote.customer", JSON.stringify(result.customer));
		return result.customer;
	},
	async register(credentials) {
		const result = await request("/api/v1/auth/register", {
			method: "POST",
			body: JSON.stringify(credentials),
		});
		localStorage.setItem("fieldnote.customer", JSON.stringify(result.customer));
		return result.customer;
	},
	async listProducts({ q = "", category = "All gear" } = {}) {
		const params = new URLSearchParams();
		if (q.trim()) params.set("q", q.trim());
		if (category !== "All gear") params.set("category", category);
		const result = await request(`/api/v1/products/?${params}`);
		return result.items.map(normalizeProduct);
	},
	async getProduct(slug) {
		const result = await this.listProducts({ q: slug.replaceAll("-", " ") });
		return result.find((product) => product.slug === slug) || null;
	},
	async signIn(credentials) {
		const result = await request("/api/v1/auth/session", {
			method: "POST",
			body: JSON.stringify(credentials),
		});
		localStorage.setItem("fieldnote.customer", JSON.stringify(result.customer));
		return result.customer;
	},
	async signOut() {
		await request("/api/v1/auth/session", { method: "DELETE" });
		localStorage.removeItem("fieldnote.customer");
	},
	continueWithGoogle() {
		window.location.assign(`${API_BASE_URL}/api/v1/auth/google/login`);
	},
	currentCustomer() {
		try { return JSON.parse(localStorage.getItem("fieldnote.customer")); } catch { return null; }
	},
	async listCart() {
		const result = await request("/api/v1/cart/");
		return {
			total: Number(result.total),
			items: result.items.map((item) => ({
				...normalizeProduct(item),
				itemId: item.id,
				productId: item.product_id,
				quantity: item.quantity,
				lineTotal: Number(item.line_total),
			})),
		};
	},
	async addCartItem(productId, quantity = 1) {
		await request("/api/v1/cart/items", { method: "POST", body: JSON.stringify({ product_id: productId, quantity }) });
		return this.listCart();
	},
	async updateCartItem(itemId, quantity) {
		await request(`/api/v1/cart/items/${itemId}`, { method: "PATCH", body: JSON.stringify({ quantity }) });
		return this.listCart();
	},
	async removeCartItem(itemId) {
		await request(`/api/v1/cart/items/${itemId}`, { method: "DELETE" });
		return this.listCart();
	},
	async placeOrder() {
		return request("/api/v1/orders/", { method: "POST", body: "{}" });
	},
	async listOrders() {
		const result = await request("/api/v1/orders/");
		return result.items.map((order) => ({
			...order,
			date: order.created_at.slice(0, 10),
			total: Number(order.total),
			status: order.status[0].toUpperCase() + order.status.slice(1),
			names: order.items.map((item) => item.name),
		}));
	},
	async adminListProducts() {
		const result = await request("/api/v1/products/?limit=100");
		return result.items.map(normalizeProduct);
	},
	async createProduct(product) {
		return normalizeProduct(await request("/api/v1/products/", { method: "POST", body: JSON.stringify(product) }));
	},
	async updateProduct(productId, product) {
		return normalizeProduct(await request(`/api/v1/products/${productId}`, { method: "PATCH", body: JSON.stringify(product) }));
	},
	async deleteProduct(productId) {
		return request(`/api/v1/products/${productId}`, { method: "DELETE" });
	},
	async uploadProductImage(productId, file, onProgress = () => {}) {
		const validationError = validateProductImage(file);
		if (validationError) throw new Error(validationError);
		const ticket = await request(`/api/v1/products/${productId}/image-upload`, {
			method: "POST",
			body: JSON.stringify({ content_type: file.type, size: file.size }),
		});
		if (ticket.content_type !== file.type) {
			throw new Error("The upload link was issued for a different image type. Please select the image again.");
		}
		try {
			await uploadToS3(ticket.upload_url, file, onProgress);
		} catch (error) {
			throw error instanceof Error ? error : new Error("Image upload failed.");
		}
		return normalizeProduct(await request(`/api/v1/products/${productId}/image/confirm`, {
			method: "POST",
			body: JSON.stringify({ upload_id: ticket.upload_id, object_key: ticket.object_key }),
		}));
	},
	async deleteProductImage(productId) {
		return request(`/api/v1/products/${productId}/image`, { method: "DELETE" });
	},
};
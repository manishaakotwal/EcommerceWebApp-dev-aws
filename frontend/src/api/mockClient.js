const products = [
  {
    id: 1,
    slug: "cedar-travel-mug",
    name: "Cedar Travel Mug",
    category: "Camp Kitchen",
    description: "Recycled stainless steel, sized for a quiet start outside.",
    detail: "A durable reusable cup for trail mornings and everyday travel, made from recycled stainless steel.",
    price: 24,
    stock: 18,
    image: "https://images.unsplash.com/photo-1514228742587-6b1558fcca3d?auto=format&fit=crop&w=1100&q=85",
    imageAlt: "Ceramic mug on a wooden outdoor table",
    specs: [["Capacity", "355 ml"], ["Material", "Recycled stainless steel"]],
  },
  {
    id: 2,
    slug: "ridge-daypack-22l",
    name: "Ridge Daypack 22L",
    category: "Packs",
    description: "A light, all-day pack with room for the essentials.",
    detail: "A balanced 22-liter carry with a breathable back panel and weather-ready recycled shell.",
    price: 68,
    stock: 12,
    image: "https://images.unsplash.com/photo-1553062407-98eeb64c6a62?auto=format&fit=crop&w=1100&q=85",
    imageAlt: "Compact daypack ready for a trail",
    specs: [["Capacity", "22 liters"], ["Material", "Recycled ripstop"]],
  },
  {
    id: 3,
    slug: "merino-camp-socks",
    name: "Merino Camp Socks",
    category: "Clothing",
    description: "Soft merino warmth for cool trail starts and camp evenings.",
    detail: "A cushioned merino blend built for long days out and slow evenings back at camp.",
    price: 18,
    stock: 4,
    image: "https://images.unsplash.com/photo-1586350977771-b3b0abd50c82?auto=format&fit=crop&w=1100&q=85",
    imageAlt: "Folded wool socks in a muted outdoor color",
    specs: [["Blend", "Merino wool"], ["Fit", "Mid-calf"]],
  },
];

let cart = [
  { itemId: 1, productId: 1, quantity: 1 },
  { itemId: 2, productId: 2, quantity: 1 },
];
let customer = null;
let orders = [
  { id: "EC-1048", date: "2026-11-21", total: 92, status: "Preparing", names: ["Cedar Travel Mug", "Ridge Daypack 22L"] },
  { id: "EC-1044", date: "2026-11-16", total: 18, status: "Shipped", names: ["Merino Camp Socks"] },
];

export function resetMockState() {
  cart = [
    { itemId: 1, productId: 1, quantity: 1 },
    { itemId: 2, productId: 2, quantity: 1 },
  ];
  customer = null;
  orders = [
    { id: "EC-1048", date: "2026-11-21", total: 92, status: "Preparing", names: ["Cedar Travel Mug", "Ridge Daypack 22L"] },
    { id: "EC-1044", date: "2026-11-16", total: 18, status: "Shipped", names: ["Merino Camp Socks"] },
  ];
}

const wait = () => new Promise((resolve) => setTimeout(resolve, 120));
const cartItem = (line) => {
  const product = products.find((entry) => entry.id === line.productId);
  return { ...product, itemId: line.itemId, quantity: line.quantity, lineTotal: product.price * line.quantity };
};

export const mockClient = {
  async listProducts({ q = "", category = "All gear" } = {}) {
    await wait();
    const query = q.trim().toLowerCase();
    return products.filter((product) =>
      (category === "All gear" || product.category === category) &&
      (!query || `${product.name} ${product.category}`.toLowerCase().includes(query)),
    );
  },
  async getProduct(slug) {
    await wait();
    return products.find((product) => product.slug === slug) ?? null;
  },
  async signIn({ email, password }) {
    await wait();
    if (!email || password.length < 8) throw new Error("Use an email and a password of at least 8 characters.");
    customer = { name: email.split("@")[0].replace(/[._-]/g, " "), email };
    return customer;
  },
  async signOut() {
    customer = null;
  },
  currentCustomer() {
    return customer;
  },
  async listCart() {
    await wait();
    const items = cart.map(cartItem);
    return { items, total: items.reduce((sum, item) => sum + item.lineTotal, 0) };
  },
  async addCartItem(productId, quantity = 1) {
    const existing = cart.find((line) => line.productId === productId);
    if (existing) existing.quantity = Math.min(existing.quantity + quantity, 99);
    else cart.push({ itemId: Date.now(), productId, quantity });
    return this.listCart();
  },
  async updateCartItem(itemId, quantity) {
    const line = cart.find((entry) => entry.itemId === itemId);
    if (line) line.quantity = quantity;
    return this.listCart();
  },
  async removeCartItem(itemId) {
    cart = cart.filter((line) => line.itemId !== itemId);
    return this.listCart();
  },
  async placeOrder() {
    if (!customer) throw new Error("Sign in to place your order.");
    const summary = await this.listCart();
    if (!summary.items.length) throw new Error("Your cart is empty.");
    const order = {
      id: `EC-${1050 + orders.length}`,
      date: new Date().toISOString().slice(0, 10),
      total: summary.total,
      status: "Preparing",
      names: summary.items.map((item) => item.name),
    };
    orders = [order, ...orders];
    cart = [];
    return order;
  },
  async listOrders() {
    await wait();
    return [...orders];
  },
};
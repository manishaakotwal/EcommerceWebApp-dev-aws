import { beforeEach, describe, expect, it, vi } from "vitest";
import { client, MAX_PRODUCT_IMAGE_SIZE, validateProductImage } from "./index";

describe("API client", () => {
  beforeEach(() => {
    vi.restoreAllMocks();
    vi.unstubAllGlobals();
    localStorage.clear();
  });

  it("uses the backend product response for catalog data", async () => {
    vi.stubGlobal("fetch", vi.fn().mockResolvedValue(new Response(JSON.stringify({
      items: [{ id: 1, name: "Cedar Travel Mug", category: "Camp Kitchen", price: "24.00", stock: 2, description: "Trail mug", image_url: "/api/v1/products/1/image" }],
      total: 1,
    }), { status: 200, headers: { "Content-Type": "application/json" } })));

    const products = await client.listProducts({ category: "Camp Kitchen" });
    expect(products[0].slug).toBe("cedar-travel-mug");
    expect(products[0].price).toBe(24);
    expect(products[0].image).toBe("http://127.0.0.1:8001/api/v1/products/1/image");
    expect(products[0].hasStoredImage).toBe(true);
    expect(fetch).toHaveBeenCalledWith(
      "http://127.0.0.1:8001/api/v1/products/?category=Camp+Kitchen",
      expect.objectContaining({ credentials: "include" }),
    );
  });

  it("places orders through the payment-free orders endpoint", async () => {
    vi.stubGlobal("fetch", vi.fn().mockResolvedValue(new Response(JSON.stringify({ id: 1 }), { status: 201 })));
    await client.placeOrder();
    expect(fetch).toHaveBeenCalledWith("http://127.0.0.1:8001/api/v1/orders/", expect.objectContaining({ method: "POST", body: "{}" }));
  });

  it("uploads a product image directly to S3 and confirms it with the API", async () => {
    const uploaded = { id: 8, name: "Trail Bottle", category: "Camp Kitchen", price: "18.00", stock: 4, image_url: "/api/v1/products/8/image" };
    const fetchMock = vi.fn()
      .mockResolvedValueOnce(new Response(JSON.stringify({
        upload_id: "upload-123",
        upload_url: "https://bucket.s3.amazonaws.com/",
        object_key: "product-uploads/8/image.png",
        content_type: "image/png",
        expires_in: 300,
      }), { status: 201, headers: { "Content-Type": "application/json" } }))
      .mockResolvedValueOnce(new Response(JSON.stringify(uploaded), { status: 200, headers: { "Content-Type": "application/json" } }));
    let xhr;
    class MockXMLHttpRequest {
      constructor() {
        xhr = this;
        this.upload = { addEventListener: (event, callback) => { this.progressCallback = callback; } };
        this.listeners = {};
        this.status = 200;
        this.withCredentials = true;
      }
      open(method, url) { this.method = method; this.url = url; }
      setRequestHeader(name, value) { this.header = [name, value]; }
      addEventListener(event, callback) { this.listeners[event] = callback; }
      send(body) {
        this.body = body;
        this.progressCallback({ lengthComputable: true, loaded: body.size, total: body.size });
        this.listeners.load();
      }
    }
    vi.stubGlobal("fetch", fetchMock);
    vi.stubGlobal("XMLHttpRequest", MockXMLHttpRequest);

    const file = new File([new Uint8Array([1, 2, 3])], "bottle.png", { type: "image/png" });
    const progress = vi.fn();
    const result = await client.uploadProductImage(8, file, progress);

    expect(result.image).toBe("http://127.0.0.1:8001/api/v1/products/8/image");
    expect(xhr.method).toBe("PUT");
    expect(xhr.url).toBe("https://bucket.s3.amazonaws.com/");
    expect(xhr.header).toEqual(["Content-Type", "image/png"]);
    expect(xhr.withCredentials).toBe(false);
    expect(xhr.body).toBe(file);
    expect(progress).toHaveBeenCalledWith(100);
    expect(JSON.parse(fetchMock.mock.calls[1][1].body)).toEqual({ upload_id: "upload-123", object_key: "product-uploads/8/image.png" });
  });

  it("validates image MIME types and size before requesting an upload", () => {
    expect(validateProductImage(new File(["ok"], "ok.avif", { type: "image/avif" }))).toBeNull();
    expect(validateProductImage(new File(["x"], "bad.gif", { type: "image/gif" }))).toMatch(/JPEG, PNG, WebP, or AVIF/);
    const oversized = new File([new Uint8Array(MAX_PRODUCT_IMAGE_SIZE + 1)], "large.png", { type: "image/png" });
    expect(validateProductImage(oversized)).toMatch(/5 MB or smaller/);
  });

  it("reports S3 PUT failures and does not call confirmation", async () => {
    vi.stubGlobal("fetch", vi.fn().mockResolvedValue(new Response(JSON.stringify({
      upload_id: "upload-123",
      upload_url: "https://bucket.s3.amazonaws.com/",
      object_key: "product-uploads/8/image.png",
      content_type: "image/png",
      expires_in: 300,
    }), { status: 201, headers: { "Content-Type": "application/json" } })));
    class FailedXMLHttpRequest {
      upload = { addEventListener() {} };
      status = 403;
      open() {}
      setRequestHeader() {}
      addEventListener(event, callback) { if (event === "load") this.load = callback; }
      send() { this.load(); }
    }
    vi.stubGlobal("XMLHttpRequest", FailedXMLHttpRequest);
    const file = new File(["bad credentials"], "bottle.png", { type: "image/png" });

    await expect(client.uploadProductImage(8, file)).rejects.toThrow("Image upload failed (403)");
    expect(fetch).toHaveBeenCalledTimes(1);
  });
});
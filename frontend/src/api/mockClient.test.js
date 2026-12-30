import { beforeEach, describe, expect, it } from "vitest";
import { mockClient, resetMockState } from "./mockClient";

describe("mock storefront client", () => {
  beforeEach(async () => {
    resetMockState();
    await mockClient.signIn({ email: "avery@example.com", password: "trail-pass" });
  });

  it("filters products by name and category", async () => {
    const matches = await mockClient.listProducts({ q: "mug", category: "Camp Kitchen" });
    expect(matches.map((product) => product.slug)).toEqual(["cedar-travel-mug"]);
  });

  it("places a payment-free order and empties the cart", async () => {
    await mockClient.addCartItem(3, 1);
    const order = await mockClient.placeOrder();
    expect(order.total).toBeGreaterThan(0);
    expect(order).not.toHaveProperty("payment");
    expect((await mockClient.listCart()).items).toHaveLength(0);
  });
});
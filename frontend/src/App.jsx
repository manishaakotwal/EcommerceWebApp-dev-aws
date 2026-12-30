import { useEffect, useState } from "react";
import { Link, Navigate, Route, Routes, useNavigate, useParams } from "react-router-dom";
import { BrowserRouter } from "react-router-dom";
import { Button, Input, Spinner } from "@fluentui/react-components";
import {
  ArrowLeft,
  ArrowRight,
  ArrowUpRight,
  Check,
  Grid2X2,
  Leaf,
  Minus,
  PackageCheck,
  Plus,
  Search,
  ShoppingBag,
  Trash2,
  UserRound,
  X,
} from "lucide-react";
import { client, MAX_PRODUCT_IMAGE_SIZE, validateProductImage } from "./api";

const money = (amount) => new Intl.NumberFormat("en-US", { style: "currency", currency: "USD" }).format(amount);
const categories = ["All gear", "Camp Kitchen", "Packs", "Clothing"];
const IMAGE_PLACEHOLDER = `data:image/svg+xml,${encodeURIComponent('<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 640 480"><rect width="640" height="480" fill="#e9ece6"/><path d="M180 330l95-105 70 75 55-55 80 85H180z" fill="#9bab9f"/><circle cx="420" cy="150" r="34" fill="#e6a184"/><text x="320" y="410" text-anchor="middle" fill="#63716a" font-family="sans-serif" font-size="20">Image unavailable</text></svg>')}`;

function ProductImage({ product, className, loading }) {
  const [source, setSource] = useState(product.image);
  const [refreshed, setRefreshed] = useState(false);
  useEffect(() => {
    setSource(product.image);
    setRefreshed(false);
  }, [product.image]);

  function handleError() {
    if (product.hasStoredImage && !refreshed) {
      setRefreshed(true);
      setSource(`${product.image}${product.image.includes("?") ? "&" : "?"}refresh=${Date.now()}`);
    } else if (source !== product.fallbackImage) {
      setSource(product.fallbackImage);
    } else if (source !== IMAGE_PLACEHOLDER) {
      setSource(IMAGE_PLACEHOLDER);
    }
  }

  return <img className={className} src={source} alt={product.imageAlt || product.name} loading={loading} onError={handleError} />;
}

function SiteHeader({ customer, cartCount, onSignIn, onSignOut }) {
  return (
    <>
      <header className="site-header">
        <Link className="brand" to="/" aria-label="Fieldnote Supply home">
          <span className="brand-mark"><Leaf size={17} strokeWidth={2.2} /></span>
          <span>Fieldnote <b>Supply</b></span>
        </Link>
        <div className="header-actions">
          {customer ? (
            <Button appearance="subtle" className="account-button" icon={<UserRound size={17} />} onClick={onSignOut} title="Sign out">
              <span className="account-name">{customer.name.split(" ")[0]}</span>
            </Button>
          ) : (
            <Button appearance="subtle" className="account-button" icon={<UserRound size={17} />} onClick={onSignIn} title="Sign in">
              <span className="account-name">Sign in</span>
            </Button>
          )}
          <Link className="header-cart" to="/cart" aria-label={`Cart, ${cartCount} items`}>
            <ShoppingBag size={19} />
            <span>Cart</span>
            {cartCount > 0 && <span className="cart-count">{cartCount}</span>}
          </Link>
        </div>
      </header>
      <nav className="store-nav" aria-label="Store">
        <Link to="/" className="nav-link"><Grid2X2 size={15} />Catalog</Link>
        <Link to="/cart" className="nav-link"><ShoppingBag size={15} />Cart</Link>
        <Link to="/orders" className="nav-link"><PackageCheck size={15} />Orders</Link>
        {customer?.role === "admin" && <Link to="/admin" className="nav-link"><PackageCheck size={15} />Admin</Link>}
        <span className="nav-note">Field-tested essentials, thoughtfully chosen.</span>
      </nav>
    </>
  );
}

function SignInDialog({ onClose, onSignedIn }) {
  const [mode, setMode] = useState("signin");
  const [name, setName] = useState("");
  const [email, setEmail] = useState("avery@example.com");
  const [password, setPassword] = useState("trail-password");
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);

  async function submit(event) {
    event.preventDefault();
    setBusy(true);
    setError("");
    try {
      onSignedIn(await (mode === "signin" ? client.signIn({ email, password }) : client.register({ name, email, password })));
      onClose();
    } catch (reason) {
      setError(reason.message || "Unable to sign in.");
    } finally {
      setBusy(false);
    }
  }

  return (
    <div className="dialog-backdrop" role="presentation" onMouseDown={(event) => event.target === event.currentTarget && onClose()}>
      <section className="signin-dialog" role="dialog" aria-modal="true" aria-labelledby="signin-title">
        <button className="icon-button dialog-close" type="button" onClick={onClose} aria-label="Close sign in"><X size={18} /></button>
        <span className="dialog-mark"><Leaf size={20} /></span>
        <p className="eyebrow">FIELDNOTE SUPPLY</p>
        <h2 id="signin-title">{mode === "signin" ? "Good to have you back." : "Start your field note."}</h2>
        <form onSubmit={submit} className="signin-form">
          {mode === "register" && <label>Your name<Input required value={name} onChange={(event) => setName(event.target.value)} /></label>}
          <label>Email address<Input required type="email" value={email} onChange={(event) => setEmail(event.target.value)} /></label>
          <label>Password<Input required type="password" minLength={8} value={password} onChange={(event) => setPassword(event.target.value)} /><small className="field-hint">Use 8 to 128 characters.</small></label>
          {error && <p className="form-error" role="alert">{error}</p>}
          <Button appearance="primary" type="submit" disabled={busy} icon={busy ? <Spinner size="tiny" /> : <ArrowRight size={16} />}>
            {mode === "signin" ? "Sign in" : "Create account"}
          </Button>
          {mode === "signin" && <Button appearance="outline" type="button" onClick={client.continueWithGoogle}>Continue with Google</Button>}
          <button className="dialog-switch" type="button" onClick={() => { setMode(mode === "signin" ? "register" : "signin"); setError(""); }}>
            {mode === "signin" ? "Need an account? Create one" : "Already have an account? Sign in"}
          </button>
        </form>
      </section>
    </div>
  );
}

function CatalogPage({ onCartChange }) {
  const [query, setQuery] = useState("");
  const [category, setCategory] = useState(categories[0]);
  const [products, setProducts] = useState([]);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    let active = true;
    setLoading(true);
    client.listProducts({ q: query, category }).then((items) => {
      if (active) setProducts(items);
    }).finally(() => active && setLoading(false));
    return () => { active = false; };
  }, [query, category]);

  return (
    <main className="page-content">
      <section className="catalog-hero">
        <div className="hero-copy">
          <p className="eyebrow">FIELD-TESTED ESSENTIALS</p>
          <h1>Good gear<br />for the long way.</h1>
          <p>Thoughtful kit for camp mornings, changing weather, and the miles between.</p>
          <a className="hero-link" href="#catalog-products">Explore the collection <ArrowRight size={17} /></a>
        </div>
        <div className="hero-caption"><span>01 / OUTSIDE, OFTEN</span><span>Made for the miles ahead</span></div>
      </section>
      <section className="catalog-section" id="catalog-products">
        <div className="section-heading">
          <div><p className="eyebrow">THE FIELD KIT</p><h2>Find your next favorite.</h2></div>
          <span className="result-count">{loading ? "Refreshing" : `${products.length} pieces`}</span>
        </div>
        <div className="catalog-tools">
          <div className="category-tabs" role="group" aria-label="Filter by category">
            {categories.map((option) => (
              <button key={option} type="button" className={category === option ? "category-tab active" : "category-tab"} onClick={() => setCategory(option)}>{option}</button>
            ))}
          </div>
          <label className="search-field"><Search size={16} /><Input aria-label="Search products" placeholder="Search the collection" value={query} onChange={(event) => setQuery(event.target.value)} /></label>
        </div>
        {loading ? (
          <div className="product-grid" aria-label="Loading catalog" role="status">{[1, 2, 3].map((item) => <div className="product-skeleton" key={item}><div /><span /><span /></div>)}</div>
        ) : products.length ? (
          <div className="product-grid">
            {products.map((product, index) => (
              <article className="product-card" key={product.id} style={{ "--card-index": index }}>
                <Link to={`/products/${product.slug}`} className="product-image-link" aria-label={`View ${product.name}`}>
                  <ProductImage product={product} className="product-image" loading="lazy" />
                  {product.stock < 6 && <span className="image-label">LOW STOCK</span>}
                  <span className="image-arrow"><ArrowUpRight size={17} /></span>
                </Link>
                <div className="product-meta"><span>{product.category}</span><span className={product.stock < 6 ? "stock-low" : "stock-good"}><i />{product.stock < 6 ? "Low stock" : "In stock"}</span></div>
                <Link to={`/products/${product.slug}`} className="product-title">{product.name}</Link>
                <p className="product-description">{product.description}</p>
                <div className="product-footer"><strong>{money(product.price)}</strong><Link to={`/products/${product.slug}`} className="text-action">Discover <ArrowRight size={15} /></Link></div>
              </article>
            ))}
          </div>
        ) : <div className="empty-results"><Search size={24} /><h3>No gear found</h3><p>Try a different search or category.</p></div>}
      </section>
      <footer className="site-footer"><span>FIELDNOTE SUPPLY</span><span>Considered gear for the good outside.</span><span>© 2026</span></footer>
    </main>
  );
}

function ProductDetailPage({ onCartChange }) {
  const { slug } = useParams();
  const [product, setProduct] = useState(null);
  const [quantity, setQuantity] = useState(1);
  const [added, setAdded] = useState(false);
  useEffect(() => { client.getProduct(slug).then(setProduct); }, [slug]);

  if (!product) return <main className="page-content detail-loading"><Spinner label="Loading product" /></main>;
  async function addToCart() {
    await client.addCartItem(product.id, quantity);
    onCartChange();
    setAdded(true);
    window.setTimeout(() => setAdded(false), 1800);
  }

  return (
    <main className="page-content detail-page">
      <Link to="/" className="back-link"><ArrowLeft size={16} />All gear <span>/</span>{product.category}</Link>
      <section className="detail-layout">
        <div className="detail-photo-wrap"><ProductImage product={product} className="detail-photo" /><span className="photo-index">FIELD KIT / {String(product.id).padStart(2, "0")}</span></div>
        <div className="detail-copy">
          <p className="eyebrow">{product.category.toUpperCase()} · FIELDNOTE OBJECTS</p>
          <h1>{product.name}</h1>
          <p className="detail-price">{money(product.price)}</p>
          <div className="availability"><i />{product.stock < 6 ? `Only ${product.stock} left` : "In stock, ready for the trail"}</div>
          <p className="detail-description">{product.detail}</p>
          <dl className="spec-list">{product.specs.map(([label, value]) => <div key={label}><dt>{label}</dt><dd>{value}</dd></div>)}<div><dt>Category</dt><dd>{product.category}</dd></div></dl>
          <div className="detail-actions">
            <div className="quantity-control" aria-label="Quantity">
              <button type="button" onClick={() => setQuantity(Math.max(1, quantity - 1))} aria-label="Decrease quantity"><Minus size={15} /></button>
              <span>{quantity}</span>
              <button type="button" onClick={() => setQuantity(Math.min(product.stock, quantity + 1))} aria-label="Increase quantity"><Plus size={15} /></button>
            </div>
            <Button appearance="primary" icon={added ? <Check size={17} /> : <ShoppingBag size={17} />} onClick={addToCart}>{added ? "Added to your cart" : "Add to cart"}</Button>
          </div>
          <p className="no-payment-note">Orders are recorded here. Payment is not collected in this app.</p>
        </div>
      </section>
      <Link className="continue-link" to="/">More from the field kit <ArrowRight size={16} /></Link>
    </main>
  );
}

function CartPage({ customer, onSignIn, onCartChange }) {
  const navigate = useNavigate();
  const [cart, setCart] = useState({ items: [], total: 0 });
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);
  async function refresh() { setCart(await client.listCart()); onCartChange(); }
  useEffect(() => { if (customer) refresh(); }, [customer]);

  async function placeOrder() {
    if (!customer) { onSignIn(); return; }
    setBusy(true);
    setError("");
    try {
      await client.placeOrder();
      await refresh();
      navigate("/orders");
    } catch (reason) {
      setError(reason.message || "Your order could not be placed.");
    } finally { setBusy(false); }
  }

  return (
    <main className="page-content inner-page">
      <div className="section-heading cart-heading"><div><p className="eyebrow">YOUR FIELD KIT</p><h1>Your cart<span className="heading-count">{cart.items.length}</span></h1></div><Link to="/" className="continue-link"><ArrowLeft size={16} />Continue shopping</Link></div>
      {error && <div className="alert-banner" role="alert"><span>{error}</span><button type="button" onClick={() => setError("")}>Dismiss</button></div>}
      <div className="cart-layout">
        <section className="cart-lines" aria-label="Cart items">
          {cart.items.length ? cart.items.map((item) => (
            <article className="cart-line" key={item.itemId}>
              <Link to={`/products/${item.slug}`} className="cart-thumb"><ProductImage product={item} className="cart-thumb-image" /></Link>
              <div className="cart-line-main"><span className="eyebrow">{item.category}</span><Link to={`/products/${item.slug}`} className="cart-line-title">{item.name}</Link><span className="cart-line-price">{money(item.price)} each</span>
                <div className="line-controls"><div className="quantity-control compact"><button type="button" aria-label={`Decrease ${item.name} quantity`} onClick={async () => { await client.updateCartItem(item.itemId, Math.max(1, item.quantity - 1)); await refresh(); }}><Minus size={14} /></button><span>{item.quantity}</span><button type="button" aria-label={`Increase ${item.name} quantity`} onClick={async () => { await client.updateCartItem(item.itemId, item.quantity + 1); await refresh(); }}><Plus size={14} /></button></div><button className="remove-button" type="button" onClick={async () => { await client.removeCartItem(item.itemId); await refresh(); }}><Trash2 size={14} />Remove</button></div>
              </div>
              <strong className="line-total">{money(item.lineTotal)}</strong>
            </article>
          )) : <div className="empty-cart"><span className="empty-icon"><ShoppingBag size={24} /></span><h2>Your pack is still light.</h2><p>Find a few field-tested favorites for the next trip.</p><Link className="button-link" to="/">Browse the collection <ArrowRight size={16} /></Link></div>}
          <div className="saved-empty"><span className="saved-mark"><Check size={17} /></span><div><strong>Nothing saved for later</strong><p>Keep an eye on the catalog for gear you want to come back to.</p></div></div>
        </section>
        <aside className="order-summary">
          <p className="eyebrow">READY WHEN YOU ARE</p><h2>Order summary</h2>
          <div className="summary-row"><span>Items ({cart.items.reduce((sum, item) => sum + item.quantity, 0)})</span><strong>{money(cart.total)}</strong></div>
          <div className="summary-row"><span>Shipping</span><span>Calculated later</span></div>
          <div className="summary-total"><span>Current total</span><strong>{money(cart.total)}</strong></div>
          <Button appearance="primary" disabled={!cart.items.length || busy} icon={busy ? <Spinner size="tiny" /> : <ArrowRight size={16} />} onClick={placeOrder}>Place order</Button>
          <p className="no-payment-note">No payment details requested or collected.</p>
          {!customer && <button className="summary-signin" type="button" onClick={onSignIn}>Sign in to place your order</button>}
        </aside>
      </div>
    </main>
  );
}

function OrdersPage() {
  const [orders, setOrders] = useState([]);
  const [error, setError] = useState("");
  const [loading, setLoading] = useState(true);
  async function loadOrders() {
    setLoading(true);
    try { setOrders(await client.listOrders()); setError(""); }
    catch { setError("Order updates are delayed. Your saved history is shown below."); }
    finally { setLoading(false); }
  }
  useEffect(() => { loadOrders(); }, []);

  return (
    <main className="page-content inner-page orders-page">
      <div className="section-heading"><div><p className="eyebrow">THE TRAIL SO FAR</p><h1>Your orders</h1></div><span className="result-count">{orders.length} recent orders</span></div>
      {error && <div className="alert-banner" role="alert"><div><strong>Order updates are delayed</strong><p>{error}</p></div><Button appearance="outline" icon={<ArrowRight size={15} />} onClick={loadOrders}>Retry</Button></div>}
      {loading ? <div className="loading-orders"><Spinner label="Loading order history" /></div> : orders.length ? <div className="order-list">{orders.map((order) => <article className="order-row" key={order.id}><div className="order-identity"><span className="order-icon"><PackageCheck size={20} /></span><div><h2>Order {order.id}</h2><p>Placed {new Date(`${order.date}T12:00:00`).toLocaleDateString("en-US", { month: "short", day: "numeric", year: "numeric" })} · {order.names.join(" and ")}</p></div></div><div className="order-meta"><strong>{money(order.total)}</strong><span className={order.status === "Shipped" ? "status shipped" : "status preparing"}><i />{order.status}</span></div></article>)}</div> : <div className="empty-cart"><span className="empty-icon"><PackageCheck size={24} /></span><h2>No orders yet.</h2><p>Your next good day outside can start with the right gear.</p><Link className="button-link" to="/">Browse the collection <ArrowRight size={16} /></Link></div>}
      <Link className="continue-link" to="/">Back to the catalog <ArrowRight size={16} /></Link>
    </main>
  );
}

function AdminPage() {
  const emptyProduct = { name: "", category: "", description: "", price: "", stock: "" };
  const [products, setProducts] = useState([]);
  const [draft, setDraft] = useState(emptyProduct);
  const [editingId, setEditingId] = useState(null);
  const [imageFile, setImageFile] = useState(null);
  const [imagePreview, setImagePreview] = useState("");
  const [imageProgress, setImageProgress] = useState(0);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  async function load() {
    try { setProducts(await client.adminListProducts()); }
    catch (reason) { setError(reason.message); }
  }
  useEffect(() => { load(); }, []);
  useEffect(() => {
    if (!imageFile) {
      setImagePreview("");
      return undefined;
    }
    const previewUrl = URL.createObjectURL(imageFile);
    setImagePreview(previewUrl);
    return () => URL.revokeObjectURL(previewUrl);
  }, [imageFile]);

  function selectImage(event) {
    const file = event.target.files?.[0];
    if (!file) return;
    const validationError = validateProductImage(file);
    if (validationError) {
      setImageFile(null);
      setImageProgress(0);
      setError(validationError);
      event.target.value = "";
      return;
    }
    setError("");
    setImageProgress(0);
    setImageFile(file);
    event.target.value = "";
  }

  async function create(event) {
    event.preventDefault();
    setBusy(true);
    setError("");
    try {
      const payload = { ...draft, price: Number(draft.price), stock: Number(draft.stock) };
      const saved = editingId
        ? await client.updateProduct(editingId, payload)
        : await client.createProduct(payload);
      setEditingId(saved.id);
      if (imageFile) await client.uploadProductImage(saved.id, imageFile, setImageProgress);
      setDraft(emptyProduct);
      setEditingId(null);
      setImageFile(null);
      await load();
    } catch (reason) { setError(reason.message); }
    finally { setBusy(false); }
  }
  async function remove(id) {
    try { await client.deleteProduct(id); await load(); }
    catch (reason) { setError(reason.message); }
  }
  async function removeImage(productId) {
    try { await client.deleteProductImage(productId); await load(); }
    catch (reason) { setError(reason.message); }
  }
  return (
    <main className="page-content inner-page admin-page">
      <div className="section-heading"><div><p className="eyebrow">CONTROL ROOM</p><h1>Product management</h1></div><span className="result-count">Admin only</span></div>
      {error && <p className="form-error" role="alert">{error}</p>}
      <form className="admin-form" onSubmit={create}>
        <Input aria-label="Product name" placeholder="Product name" required value={draft.name} onChange={(event) => setDraft({ ...draft, name: event.target.value })} />
        <Input aria-label="Category" placeholder="Category" required value={draft.category} onChange={(event) => setDraft({ ...draft, category: event.target.value })} />
        <Input aria-label="Description" placeholder="Description" value={draft.description} onChange={(event) => setDraft({ ...draft, description: event.target.value })} />
        <Input aria-label="Price" type="number" min="0.01" step="0.01" placeholder="Price" required value={draft.price} onChange={(event) => setDraft({ ...draft, price: event.target.value })} />
        <Input aria-label="Stock" type="number" min="0" placeholder="Stock" required value={draft.stock} onChange={(event) => setDraft({ ...draft, stock: event.target.value })} />
        <label className="admin-image-picker">Product image<input type="file" accept="image/jpeg,image/png,image/webp,image/avif" disabled={busy} onChange={selectImage} /><small>JPEG, PNG, WebP, or AVIF; maximum {Math.round(MAX_PRODUCT_IMAGE_SIZE / (1024 * 1024))} MB.</small></label>
        {imageFile && <div className="admin-image-preview-row"><img className="admin-image-preview" src={imagePreview} alt="Selected product preview" /><div><strong>{imageFile.name}</strong><span>{(imageFile.size / 1024).toFixed(0)} KB</span>{busy && <progress aria-label="Image upload progress" max="100" value={imageProgress} />}</div><Button appearance="subtle" type="button" disabled={busy} icon={<X size={15} />} onClick={() => { setImageFile(null); setImageProgress(0); }}>Remove selected image</Button></div>}
        <Button appearance="primary" type="submit" disabled={busy}>{busy ? "Saving…" : editingId ? "Save product" : "Add product"}</Button>
      </form>
      <div className="admin-product-list">{products.map((product) => <article className="admin-product-row" key={product.id}><div className="admin-product-info">{product.hasStoredImage && <ProductImage product={product} className="admin-product-thumb" /> }<div><strong>{product.name}</strong><span>{product.category} · {money(product.price)} · {product.stock} in stock</span></div></div><div className="admin-row-actions"><Button appearance="subtle" onClick={() => { setEditingId(product.id); setDraft({ name: product.name, category: product.category, description: product.description || "", price: product.price, stock: product.stock }); setImageFile(null); setImageProgress(0); setError(""); }}>Edit</Button>{product.hasStoredImage && <Button appearance="subtle" onClick={() => removeImage(product.id)}>Remove image</Button>}<Button appearance="subtle" icon={<Trash2 size={15} />} onClick={() => remove(product.id)} aria-label={`Delete ${product.name}`}>Delete</Button></div></article>)}</div>
    </main>
  );
}

function Storefront() {
  const [customer, setCustomer] = useState(() => client.currentCustomer());
  const [signInOpen, setSignInOpen] = useState(false);
  const [cartCount, setCartCount] = useState(2);
  async function refreshCartCount() {
    if (!customer) {
      setCartCount(0);
      return;
    }
    try {
      const cart = await client.listCart();
      setCartCount(cart.items.reduce((sum, item) => sum + item.quantity, 0));
    } catch {
      setCartCount(0);
    }
  }
  useEffect(() => { refreshCartCount(); }, [customer]);
  useEffect(() => {
    client.restoreSession().then(setCustomer).catch(() => {
      localStorage.removeItem("fieldnote.customer");
      setCustomer(null);
    });
  }, []);
  async function signOut() { await client.signOut(); setCustomer(null); }

  return (
    <>
      <SiteHeader customer={customer} cartCount={cartCount} onSignIn={() => setSignInOpen(true)} onSignOut={signOut} />
      <Routes>
        <Route path="/" element={<CatalogPage onCartChange={refreshCartCount} />} />
        <Route path="/products/:slug" element={<ProductDetailPage onCartChange={refreshCartCount} />} />
        <Route path="/cart" element={<CartPage customer={customer} onSignIn={() => setSignInOpen(true)} onCartChange={refreshCartCount} />} />
        <Route path="/orders" element={<OrdersPage />} />
        <Route path="/admin" element={customer?.role === "admin" ? <AdminPage /> : <Navigate to="/" replace />} />
        <Route path="*" element={<Navigate to="/" replace />} />
      </Routes>
      {signInOpen && <SignInDialog onClose={() => setSignInOpen(false)} onSignedIn={setCustomer} />}
    </>
  );
}

export default function App() {
  return <BrowserRouter><Storefront /></BrowserRouter>;
}
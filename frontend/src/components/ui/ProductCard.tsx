import React from 'react';
import { Link } from 'react-router-dom';
import { MapPin, ShieldCheck, ShoppingCart, Star, PackageCheck } from 'lucide-react';
import { formatINRCompact, formatQty } from '../../lib/format';
import { Badge, GradeBadge } from './Primitives';

export interface ProductItem {
  id: number;
  farmer_id: number;
  farmer_name: string;
  farmer_verified: boolean;
  farmer_rating_avg: number;
  farmer_rating_count: number;
  farm_id: number;
  farm_name: string;
  category_id: number;
  category_name: string;
  name: string;
  variety: string | null;
  description: string;
  price_per_unit: number;
  unit: string;
  min_order_qty: number;
  available_quantity: number;
  harvest_date: string | null;
  location_label: string;
  district: string;
  state: string;
  pincode: string;
  delivery_available: boolean;
  pickup_available: boolean;
  is_bulk_available: boolean;
  bulk_min_qty: number | null;
  bulk_price_per_unit: number | null;
  effective_grade: string | null;
  listing_status: string;
  images: { id: number; image_url: string; alt_text: string; is_primary: boolean }[];
}

export function ProductCard({
  product,
  onAddToCart,
  adding = false,
}: {
  product: ProductItem;
  onAddToCart?: (product: ProductItem) => void;
  adding?: boolean;
}) {
  const img = product.images.find((i) => i.is_primary)?.image_url || product.images[0]?.image_url;
  const outOfStock = product.available_quantity <= 0 || product.listing_status === 'sold_out';

  return (
    <article className="bg-cc-surface rounded-2xl border border-cc-border shadow-card hover:shadow-elevated transition-shadow flex flex-col overflow-hidden">
      <Link to={`/products/${product.id}`} className="relative block aspect-[4/3] bg-cc-soft overflow-hidden">
        {img ? (
          <img
            src={img}
            alt={product.name}
            loading="lazy"
            className="w-full h-full object-cover transition-transform duration-300 hover:scale-[1.03]"
          />
        ) : (
          <div className="w-full h-full flex items-center justify-center text-cc-muted text-sm">
            Fresh Farm Produce
          </div>
        )}
        <div className="absolute top-3 left-3 flex flex-wrap gap-1.5">
          <GradeBadge grade={product.effective_grade} />
          {product.is_bulk_available && <Badge tone="blue">Bulk Tier</Badge>}
        </div>
        {outOfStock && (
          <div className="absolute inset-0 bg-black/40 flex items-center justify-center">
            <span className="bg-white text-cc-text px-3 py-1 rounded-full text-xs font-bold">Sold Out</span>
          </div>
        )}
      </Link>

      <div className="p-4 flex flex-col flex-1">
        <div className="flex items-start justify-between gap-2">
          <div>
            <span className="text-[11px] font-semibold uppercase tracking-wider text-cc-secondary">
              {product.category_name}
            </span>
            <Link
              to={`/products/${product.id}`}
              className="block font-display text-base font-bold text-cc-text hover:text-cc-primary line-clamp-1 mt-0.5"
            >
              {product.name}
            </Link>
          </div>
        </div>

        <div className="mt-1.5 flex items-center gap-1.5 text-xs text-cc-muted">
          <Link to={`/farmers/${product.farmer_id}`} className="hover:text-cc-primary font-medium truncate">
            {product.farmer_name}
          </Link>
          {product.farmer_verified && (
            <span title="Verified CropCart Farmer" className="text-cc-primary shrink-0">
              <ShieldCheck className="w-3.5 h-3.5" aria-label="Verified farmer" />
            </span>
          )}
          {product.farmer_rating_count > 0 && (
            <span className="inline-flex items-center gap-0.5 text-amber-700 font-semibold ml-auto shrink-0">
              <Star className="w-3.5 h-3.5 fill-cc-accent text-cc-accent" />
              {Number(product.farmer_rating_avg).toFixed(1)}
            </span>
          )}
        </div>

        <div className="mt-2 flex items-center gap-1 text-xs text-cc-muted">
          <MapPin className="w-3.5 h-3.5 shrink-0 text-cc-secondary" />
          <span className="truncate">
            {product.district}, {product.state}
          </span>
        </div>

        <div className="mt-2 flex items-center gap-1.5 text-xs text-cc-muted">
          <PackageCheck className="w-3.5 h-3.5 shrink-0 text-cc-secondary" />
          <span>Avail: {formatQty(product.available_quantity, product.unit)}</span>
          {product.harvest_date && <span className="ml-auto">Harvest: {product.harvest_date}</span>}
        </div>

        <div className="mt-auto pt-4 border-t border-cc-border flex items-center justify-between gap-2">
          <div>
            <div className="font-display text-lg font-extrabold text-cc-primary tabular-nums">
              {formatINRCompact(product.price_per_unit)}
              <span className="text-xs font-medium text-cc-muted">/{product.unit}</span>
            </div>
            {product.is_bulk_available && product.bulk_price_per_unit && product.bulk_min_qty && (
              <div className="text-[11px] text-cc-muted tabular-nums">
                Bulk {formatINRCompact(product.bulk_price_per_unit)}/{product.unit} ({product.bulk_min_qty}+)
              </div>
            )}
          </div>

          {onAddToCart ? (
            <button
              type="button"
              disabled={outOfStock || adding}
              onClick={() => onAddToCart(product)}
              className="min-h-[44px] px-3.5 rounded-xl bg-cc-primary text-white hover:bg-cc-primary-dark text-xs font-semibold inline-flex items-center gap-1.5 transition-colors disabled:opacity-45"
            >
              <ShoppingCart className="w-4 h-4" />
              Add
            </button>
          ) : (
            <Link
              to={`/products/${product.id}`}
              className="min-h-[44px] px-3.5 rounded-xl border border-cc-border hover:bg-cc-soft text-xs font-semibold inline-flex items-center text-cc-text"
            >
              View
            </Link>
          )}
        </div>
      </div>
    </article>
  );
}

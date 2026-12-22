/** Map API products/options (snake_case) to the UI model used by menu components. */
export function normalizeMenu(data) {
  return {
    cafe: data.cafe,
    table: data.table,
    categories: (data.categories || []).map((c) => ({
      id: c.id,
      name: c.name,
      description: c.description,
      sortOrder: c.sort_order,
    })),
    products: (data.products || []).map((p) => ({
      id: p.id,
      categoryId: p.category_id,
      name: p.name,
      description: p.description,
      imageUrl: p.image_url,
      price: Number(p.price),
      stockQuantity: p.stock_quantity,
      isAvailable: Boolean(p.is_available),
      options: (p.options || []).map((o) => ({
        id: o.id,
        name: o.name,
        optionType: o.option_type || 'SINGLE',
        required: Boolean(o.is_required),
        minSelect: o.min_select,
        maxSelect: o.max_select,
        values: (o.values || []).map((v) => ({
          id: v.id,
          label: v.label,
          priceDelta: Number(v.price_delta),
          available: Boolean(v.is_available),
        })),
      })),
    })),
  };
}

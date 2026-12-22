/**
 * Demo menu used while the backend has no seeded data (dev preview only).
 * Shape mirrors the public API (`snake_case`) so it goes through the same
 * normalizer as real data.
 *
 * Prices are examples; replace them with the cafe's real prices.
 * Items marked with a third element get a description.
 */

const CATEGORIES = [
  {
    name: 'Main Course',
    items: [
      ['Sizzling Beef', 65000],
      ['Rice Beef Hamburg', 58000],
      ['Oyakodon', 55000],
      ['Nasi Goreng Seafood', 48000],
      ['Nasi Goreng Kampung', 38000],
      ['Nasi Goreng Beef', 45000],
      ['Mie Goreng Seafood', 45000],
      ['Mie Goreng Beef', 45000],
      ['Kwetiau Beef', 48000],
      ['Grilled Short Ribs', 85000],
      ['Curry Chicken Katsu', 52000],
      ['Breast Chicken Steak', 55000],
      ['Ayam Bumbu Rempah', 50000],
      ['Roasted Chicken Steak', 58000],
    ],
  },
  {
    name: 'Appetizer',
    items: [
      ['Tahu Cabai Garam', 28000],
      ['Pisang Goreng Original', 25000],
      ['French Fries', 30000],
      ['Chicken Spring Roll', 32000],
      ['Calamari Fritti', 38000],
      ['Spicy Chicken Wings', 42000],
      ['Fish N Chips', 45000],
      ['Cordon Blue Ball', 35000],
      ['Chicken Shrimp Ball', 35000],
      ['Chicken Karaage', 38000],
    ],
  },
  {
    name: 'Soup',
    items: [
      ['Soto Bening', 38000],
      ['Oxtail', 65000],
    ],
  },
  {
    name: 'Pasta',
    items: [
      ['Spaghetti Bolognese', 48000],
      ['Carbonara Smoked Beef', 52000],
      ['Aglio Olio Prawn', 55000],
    ],
  },
  {
    name: 'Pizza',
    items: [
      ['Texas Pizza', 65000],
      ['Napoletana Pizza', 65000],
      ['Hawaiian Pizza', 65000],
    ],
  },
  {
    name: 'Dessert Kitchen',
    items: [['Baked Sweet Potato Cheese', 35000]],
  },
  {
    name: 'Add On',
    items: [
      ['Telur', 10000, 'Telur ceplok / dadar'],
      ['Rice', 8000, 'Nasi putih'],
    ],
  },
  {
    name: 'Milk Based',
    items: [
      ['Ube Latte Hot', 32000],
      ['Tiramisu Cheese Latte', 35000],
      ['Matcha Latte Hot', 32000],
      ['Dark Chocolate Ice', 33000],
      ['Dark Chocolate Hot', 33000],
      ['Choco Hazelnut Hot', 33000],
      ['Choco Hazelnut', 33000],
    ],
  },
  {
    name: 'Healthy Drink',
    items: [
      ['Nusa Ginger', 30000],
      ['Ginger Tropic', 30000],
    ],
  },
  {
    name: 'Coffee Mocktail',
    items: [
      ['Ice Blue Espresso', 35000],
      ['Ice Black Raspberry', 35000],
      ['Ice Black Orange', 35000],
    ],
  },
  {
    name: 'Mix Juice & Smoothies',
    items: [
      ['Pink Banana', 35000],
      ['Passion Pine', 35000],
      ['Dragon Bloom', 38000],
    ],
  },
  {
    name: 'Matcha Series',
    items: [
      ['Sea Salt Strawberry Matcha', 38000],
      ['Sea Salt Ube Matcha', 38000],
      ['Sea Salt Matcha Latte', 36000],
      ['Sea Salt Mango Matcha', 38000],
    ],
  },
  {
    name: 'Artisan Tea',
    items: [
      ['Osmanthus Oolong Tea', 30000],
      ['Korean Pear Tea', 32000],
      ['Call Me Honeydew', 30000],
      ['Classic Earl Grey Tea', 30000],
      ['Chamomile Flower Tea', 30000],
    ],
  },
  {
    name: 'Flavour Tea',
    items: [
      ['Something Blue', 28000],
      ['Sea Salt Butterscotch Milk Tea', 32000],
      ['Salted Caramel Milk Tea', 32000],
      ['Lychee Tea', 28000],
      ['Lemon Tea', 25000],
      ['Earl Grey Cheese Milk Tea', 32000],
      ['Clean Ice Tea', 22000],
      ['Blewah Tea', 28000],
    ],
  },
  {
    name: 'Manual Brewing',
    items: [
      ['V60 Dripp Coffee', 35000],
      ['Japanese', 35000],
    ],
  },
  {
    name: 'Coffee',
    items: [
      ['Vanilla Coffee Latte', 32000],
      ['Suji Klepon', 35000],
      ['Sea Salt Butterscotch Coffee', 35000],
      ['Salted Caramel Coffee', 35000],
      ['Mont Blanc', 38000],
      ['Magic', 35000],
      ['Long Black Ice', 28000],
      ['Long Black Hot', 28000],
      ['Hazelnut Coffee Latte', 32000],
      ['Golden Coffee Latte', 32000],
      ['Dirty Latte', 35000],
      ['Creme Brulee Coffee', 35000],
      ['Coffee Latte', 30000],
      ['Caramel Coffee Latte', 32000],
      ['Cappuccino', 30000],
      ['Butterscotch Coffee Latte', 32000],
      ['Black Cheese Coffee', 35000],
    ],
  },
  {
    name: 'Mineral Water',
    items: [['Air Mineral', 8000]],
  },
];

const slugify = (text) =>
  text
    .toLowerCase()
    .replace(/[^a-z0-9]+/g, '-')
    .replace(/(^-|-$)/g, '');

// Same defaults as backend `app/seed_menu.py`:
// drinks get Level Gula (Normal / Less Sugar) + Level Es (Normal / Less Ice) unless hot;
// food gets Level Pedas (Tidak Pedas / Sedang / Pedas); sweetness is just an item note.
const FOOD_CATEGORIES = new Set(['Main Course', 'Appetizer', 'Soup', 'Pasta', 'Pizza']);
const NO_OPTION_CATEGORIES = new Set(['Dessert Kitchen', 'Add On', 'Mineral Water']);

function defaultOptionSpecs(categoryName, productName) {
  if (FOOD_CATEGORIES.has(categoryName)) {
    return [['Level Pedas', ['Tidak Pedas', 'Sedang', 'Pedas']]];
  }
  if (NO_OPTION_CATEGORIES.has(categoryName)) return [];
  const specs = [['Level Gula', ['Normal', 'Less Sugar']]];
  if (!productName.toLowerCase().includes('hot')) {
    specs.push(['Level Es', ['Normal', 'Less Ice']]);
  }
  return specs;
}

function buildDemoOptions(categoryName, productName) {
  const baseId = `demo-opt-${slugify(categoryName)}-${slugify(productName)}`;
  return defaultOptionSpecs(categoryName, productName).map(([name, labels], index) => ({
    id: `${baseId}-${slugify(name)}`,
    name,
    option_type: 'SINGLE',
    is_required: true,
    min_select: 1,
    max_select: 1,
    sort_order: index + 1,
    is_active: true,
    values: labels.map((label, valueIndex) => ({
      id: `${baseId}-${slugify(name)}-${slugify(label)}`,
      label,
      price_delta: 0,
      is_available: true,
      sort_order: valueIndex + 1,
    })),
  }));
}

/** Build the demo menu in the same shape the public API returns. */
export function buildDemoMenu(slug = 'suji-resto-cafe', cafeName = 'Suji Resto & Cafe') {
  const categories = [];
  const products = [];

  CATEGORIES.forEach((category, index) => {
    const categoryId = `demo-cat-${slugify(category.name)}`;
    categories.push({
      id: categoryId,
      name: category.name,
      description: null,
      sort_order: index + 1,
    });

    category.items.forEach(([name, price, description = null]) => {
      products.push({
        id: `demo-prod-${slugify(name)}`,
        category_id: categoryId,
        name,
        description,
        image_url: null,
        price,
        stock_quantity: null,
        is_available: true,
        options: buildDemoOptions(category.name, name),
      });
    });
  });

  return {
    cafe: {
      id: 'demo-cafe',
      name: cafeName,
      slug,
      timezone: 'Asia/Jakarta',
      currency: 'IDR',
      logo_url: null,
    },
    table: { id: 'demo-table', table_name: 'Demo' },
    categories,
    products,
  };
}

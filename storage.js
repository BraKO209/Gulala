(function (global) {
  "use strict";

  const STORAGE_KEY = "gulala_dashboard_v1";

  function pad2(n) {
    return String(n).padStart(2, "0");
  }

  function toLocalDateStr(dateObj) {
    const d = dateObj instanceof Date ? dateObj : new Date(dateObj);
    return `${d.getFullYear()}-${pad2(d.getMonth() + 1)}-${pad2(d.getDate())}`;
  }

  function daysAgoStr(days) {
    const d = new Date();
    d.setDate(d.getDate() - days);
    return toLocalDateStr(d);
  }

  function daysAgoIso(days, hour = 13, min = 30) {
    const d = new Date();
    d.setDate(d.getDate() - days);
    d.setHours(hour, min, 0, 0);
    return d.toISOString();
  }

  function uid(prefix = "id") {
    return `${prefix}_${Date.now().toString(36)}_${Math.random().toString(36).slice(2, 7)}`;
  }

  function createSeedState() {
    const today = toLocalDateStr(new Date());
    const y1 = daysAgoStr(1);
    const y2 = daysAgoStr(2);
    const y4 = daysAgoStr(4);
    const y6 = daysAgoStr(6);

    const ingredients = [
      { id: "ing_lechuga", name: "Lechuga" },
      { id: "ing_tomate", name: "Tomate" },
      { id: "ing_cebolla", name: "Cebolla morada" },
      { id: "ing_cheddar", name: "Queso cheddar" },
      { id: "ing_pepinillos", name: "Pepinillos" },
      { id: "ing_salsa", name: "Salsa de la casa" },
      { id: "ing_palta", name: "Palta" },
      { id: "ing_jamon", name: "Jamón" },
      { id: "ing_hielo", name: "Hielo" },
      { id: "ing_limon", name: "Rodaja de limón" }
    ];

    const extras = [
      { id: "ext_queso", name: "Extra queso cheddar", price: 1.5 },
      { id: "ext_carne", name: "Medallón extra", price: 3.5 },
      { id: "ext_tocino", name: "Tocino crocante", price: 2.0 },
      { id: "ext_huevo", name: "Huevo a la plancha", price: 1.25 },
      { id: "ext_papas", name: "Porción papas medianas", price: 2.5 },
      { id: "ext_aderezo", name: "Aderezo especial", price: 0.75 }
    ];

    const drinks = [
      { id: "drk_cola", name: "Gaseosa Cola 500ml", price: 2.5, comboExtra: 0 },
      { id: "drk_agua", name: "Agua sin gas 500ml", price: 2.0, comboExtra: 0 },
      { id: "drk_naranja", name: "Gaseosa Naranja 500ml", price: 2.5, comboExtra: 0 },
      { id: "drk_limonada", name: "Limonada fresca", price: 3.2, comboExtra: 0.7 },
      { id: "drk_cerveza", name: "Cerveza artesanal pinta", price: 4.5, comboExtra: 2.0 }
    ];

    const products = [
      {
        id: "prod_burger_clasica",
        name: "Hamburguesa Clásica",
        category: "comida",
        price: 8.5,
        description: "Carne a la plancha 160g en pan brioche artesanal.",
        active: true,
        ingredients: ["ing_lechuga", "ing_tomate", "ing_cebolla", "ing_cheddar", "ing_salsa"],
        includesDrink: false
      },
      {
        id: "prod_burger_doble",
        name: "Doble Cheddar Bacon",
        category: "comida",
        price: 11.5,
        description: "Doble carne smash, doble cheddar y salsa ahumada.",
        active: true,
        ingredients: ["ing_cheddar", "ing_cebolla", "ing_pepinillos", "ing_salsa"],
        includesDrink: false
      },
      {
        id: "prod_sandwich_pollo",
        name: "Sándwich Crispy Pollo",
        category: "comida",
        price: 9.0,
        description: "Pechuga crocante con vegetales frescos y aderezo.",
        active: true,
        ingredients: ["ing_lechuga", "ing_tomate", "ing_palta", "ing_salsa"],
        includesDrink: false
      },
      {
        id: "prod_limonada",
        name: "Limonada con Menta",
        category: "bebida",
        price: 3.2,
        description: "Jugo natural recién exprimido, refrescante.",
        active: true,
        ingredients: ["ing_hielo", "ing_limon"],
        includesDrink: false
      },
      {
        id: "prod_cola",
        name: "Gaseosa Cola 500ml",
        category: "bebida",
        price: 2.5,
        description: "Botella bien fría.",
        active: true,
        ingredients: ["ing_hielo", "ing_limon"],
        includesDrink: false
      },
      {
        id: "prod_combo_clasico",
        name: "Combo Clásico + Papas + Bebida",
        category: "combos",
        price: 11.8,
        description: "Hamburguesa Clásica, papas fritas medianas y bebida a elección.",
        active: true,
        ingredients: ["ing_lechuga", "ing_tomate", "ing_cebolla", "ing_cheddar", "ing_salsa"],
        includesDrink: true
      },
      {
        id: "prod_combo_pareja",
        name: "Combo Dúo Gulala",
        category: "combos",
        price: 21.0,
        description: "2 hamburguesas clásicas, papas grandes para compartir y bebida.",
        active: true,
        ingredients: ["ing_lechuga", "ing_tomate", "ing_cheddar", "ing_salsa"],
        includesDrink: true
      }
    ];

    const users = [
      {
        id: "usr_sofia",
        name: "Sofía Martínez",
        phone: "+54 11 5555-1204",
        email: "sofia.m@ejemplo.com",
        tag: "VIP",
        createdAt: daysAgoIso(18, 11, 0),
        notes: [
          {
            id: "note_1",
            category: "Preferencia / Alergia",
            text: "Siempre pide hamburguesa sin cebolla y con aderezo aparte.",
            createdAt: daysAgoIso(10, 14, 15)
          },
          {
            id: "note_2",
            category: "General",
            text: "Suele pedir los viernes al mediodía para retirar en mostrador.",
            createdAt: daysAgoIso(3, 12, 40)
          }
        ]
      },
      {
        id: "usr_lucas",
        name: "Lucas Gómez",
        phone: "+54 11 4444-8891",
        email: "",
        tag: "Frecuente",
        createdAt: daysAgoIso(12, 16, 20),
        notes: [
          {
            id: "note_3",
            category: "Pedido / Fiado",
            text: "Dejó seña de $10 para el evento del sábado.",
            createdAt: daysAgoIso(2, 19, 10)
          }
        ]
      },
      {
        id: "usr_valentina",
        name: "Valentina Ruiz",
        phone: "+54 11 6123-7700",
        email: "valen.ruiz@ejemplo.com",
        tag: "Nuevo",
        createdAt: daysAgoIso(1, 13, 0),
        notes: [
          {
            id: "note_4",
            category: "Seguimiento",
            text: "Consultó por opciones vegetarianas para la próxima semana.",
            createdAt: daysAgoIso(1, 13, 15)
          }
        ]
      }
    ];

    const orders = [
      {
        id: "ord_seed_1",
        number: 101,
        date: today,
        createdAt: daysAgoIso(0, 12, 20),
        customerId: "usr_sofia",
        customerName: "Sofía Martínez",
        tableNote: "Retiro mostrador",
        items: [
          {
            productId: "prod_combo_clasico",
            name: "Combo Clásico + Papas + Bebida",
            category: "combos",
            basePrice: 11.8,
            qty: 1,
            removedIngredients: ["Cebolla morada"],
            addedExtras: [{ name: "Extra queso cheddar", price: 1.5 }],
            selectedDrink: { name: "Limonada fresca", price: 0.7 },
            note: "Aderezo aparte",
            unitPrice: 14.0,
            lineTotal: 14.0
          }
        ],
        subtotal: 14.0,
        discount: 0,
        total: 14.0,
        paymentMethod: "Transferencia",
        status: "pagada"
      },
      {
        id: "ord_seed_2",
        number: 102,
        date: today,
        createdAt: daysAgoIso(0, 13, 45),
        customerId: "",
        customerName: "Cliente de paso",
        tableNote: "Mesa 2",
        items: [
          {
            productId: "prod_burger_doble",
            name: "Doble Cheddar Bacon",
            category: "comida",
            basePrice: 11.5,
            qty: 2,
            removedIngredients: [],
            addedExtras: [],
            selectedDrink: { name: "Gaseosa Cola 500ml", price: 2.5 },
            note: "",
            unitPrice: 14.0,
            lineTotal: 28.0
          }
        ],
        subtotal: 28.0,
        discount: 0,
        total: 28.0,
        paymentMethod: "Efectivo",
        status: "pagada"
      }
    ];

    const transactions = [
      {
        id: "tx_seed_1",
        type: "ingreso",
        source: "comanda",
        orderId: "ord_seed_1",
        date: today,
        createdAt: daysAgoIso(0, 12, 20),
        category: "Ventas Menú",
        description: "Comanda #101 — Sofía Martínez (Retiro mostrador)",
        amount: 14.0
      },
      {
        id: "tx_seed_2",
        type: "ingreso",
        source: "comanda",
        orderId: "ord_seed_2",
        date: today,
        createdAt: daysAgoIso(0, 13, 45),
        category: "Ventas Menú",
        description: "Comanda #102 — Mesa 2",
        amount: 28.0
      },
      {
        id: "tx_seed_3",
        type: "gasto",
        source: "manual",
        date: today,
        createdAt: daysAgoIso(0, 9, 15),
        category: "Insumos",
        description: "Compra de pan brioche y verduras frescas",
        amount: 18.5
      },
      {
        id: "tx_seed_4",
        type: "ingreso",
        source: "comanda",
        date: y1,
        createdAt: daysAgoIso(1, 20, 10),
        category: "Ventas Menú",
        description: "Cierre comandas turno noche",
        amount: 94.5
      },
      {
        id: "tx_seed_5",
        type: "gasto",
        source: "manual",
        date: y1,
        createdAt: daysAgoIso(1, 10, 30),
        category: "Bebidas",
        description: "Reposición de gaseosas y agua",
        amount: 32.0
      },
      {
        id: "tx_seed_6",
        type: "ingreso",
        source: "comanda",
        date: y2,
        createdAt: daysAgoIso(2, 21, 0),
        category: "Ventas Menú",
        description: "Ventas del día",
        amount: 112.0
      },
      {
        id: "tx_seed_7",
        type: "gasto",
        source: "manual",
        date: y2,
        createdAt: daysAgoIso(2, 11, 0),
        category: "Servicios",
        description: "Factura electricidad local",
        amount: 45.0
      },
      {
        id: "tx_seed_8",
        type: "ingreso",
        source: "manual",
        date: y4,
        createdAt: daysAgoIso(4, 15, 0),
        category: "Eventos / Catering",
        description: "Seña servicio catering oficina",
        amount: 78.0
      },
      {
        id: "tx_seed_9",
        type: "gasto",
        source: "manual",
        date: y4,
        createdAt: daysAgoIso(4, 9, 0),
        category: "Insumos",
        description: "Carne y quesos mayorista",
        amount: 54.0
      },
      {
        id: "tx_seed_10",
        type: "ingreso",
        source: "comanda",
        date: y6,
        createdAt: daysAgoIso(6, 19, 45),
        category: "Ventas Menú",
        description: "Ventas del día",
        amount: 85.0
      },
      {
        id: "tx_seed_11",
        type: "gasto",
        source: "manual",
        date: y6,
        createdAt: daysAgoIso(6, 12, 0),
        category: "Mantenimiento",
        description: "Limpieza campana y descartables",
        amount: 22.0
      }
    ];

    return {
      theme: "light",
      nextOrderSeq: 103,
      options: { ingredients, extras, drinks },
      products,
      users,
      orders,
      transactions,
      budget: {
        dailyExpenseLimit: 60,
        monthlyExpenseLimit: 1200,
        dailyIncomeGoal: 100
      }
    };
  }

  function loadState() {
    try {
      const raw = localStorage.getItem(STORAGE_KEY);
      if (!raw) {
        const seed = createSeedState();
        saveState(seed);
        return seed;
      }
      const parsed = JSON.parse(raw);
      return normalizeState(parsed);
    } catch (err) {
      console.error("Error leyendo estado local, usando datos iniciales:", err);
      return createSeedState();
    }
  }

  function normalizeState(parsed) {
    const fallback = createSeedState();
    return {
      theme: parsed.theme === "dark" ? "dark" : "light",
      nextOrderSeq: Number.isFinite(parsed.nextOrderSeq) ? parsed.nextOrderSeq : fallback.nextOrderSeq,
      options: {
        ingredients: Array.isArray(parsed.options?.ingredients) ? parsed.options.ingredients : fallback.options.ingredients,
        extras: Array.isArray(parsed.options?.extras) ? parsed.options.extras : fallback.options.extras,
        drinks: Array.isArray(parsed.options?.drinks) ? parsed.options.drinks : fallback.options.drinks
      },
      products: Array.isArray(parsed.products) ? parsed.products : fallback.products,
      users: Array.isArray(parsed.users) ? parsed.users : fallback.users,
      orders: Array.isArray(parsed.orders) ? parsed.orders : fallback.orders,
      transactions: Array.isArray(parsed.transactions) ? parsed.transactions : fallback.transactions,
      budget: {
        dailyExpenseLimit: Number(parsed.budget?.dailyExpenseLimit) || 60,
        monthlyExpenseLimit: Number(parsed.budget?.monthlyExpenseLimit) || 1200,
        dailyIncomeGoal: Number(parsed.budget?.dailyIncomeGoal) || 100
      }
    };
  }

  function saveState(state) {
    try {
      localStorage.setItem(STORAGE_KEY, JSON.stringify(state));
    } catch (err) {
      console.error("No se pudo guardar en localStorage:", err);
    }
  }

  function resetToSeed() {
    const seed = createSeedState();
    saveState(seed);
    return seed;
  }

  function createEmptyState() {
    const empty = {
      theme: "light",
      nextOrderSeq: 1,
      options: { ingredients: [], extras: [], drinks: [] },
      products: [],
      users: [],
      orders: [],
      transactions: [],
      budget: {
        dailyExpenseLimit: 60,
        monthlyExpenseLimit: 1200,
        dailyIncomeGoal: 100
      }
    };
    saveState(empty);
    return empty;
  }

  global.GulalaStorage = {
    STORAGE_KEY,
    uid,
    toLocalDateStr,
    loadState,
    saveState,
    normalizeState,
    resetToSeed,
    createEmptyState
  };
})(window);

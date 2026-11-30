(function () {
  "use strict";

  const S = window.GulalaStorage;
  let state = S.loadState();

  const ui = {
    activeTab: "menu",
    menuCategory: "todos",
    menuSearch: "",
    activeOrderItems: [],
    userSearch: "",
    userTag: "todos",
    selectedUserId: state.users[0]?.id || null,
    financePeriod: "today",
    financeCustomDate: S.toLocalDateStr(new Date()),
    movementType: "todos",
    movementSearch: ""
  };

  const EXPENSE_CATEGORIES = ["Insumos", "Bebidas", "Servicios", "Personal", "Mantenimiento", "Otros"];
  const INCOME_CATEGORIES = ["Ventas Menú", "Eventos / Catering", "Propinas", "Otros ingresos"];
  const CATEGORY_LABELS = { comida: "Comida", bebida: "Bebida", combos: "Combos" };

  // ==================== UTILIDADES ====================
  function escapeHtml(value) {
    return String(value ?? "")
      .replace(/&/g, "&amp;")
      .replace(/</g, "&lt;")
      .replace(/>/g, "&gt;")
      .replace(/"/g, "&quot;")
      .replace(/'/g, "&#39;");
  }

  function formatMoney(num) {
    const n = Number(num) || 0;
    const sign = n < 0 ? "-" : "";
    return `${sign}$${Math.abs(n).toLocaleString("es-AR", {
      minimumFractionDigits: 2,
      maximumFractionDigits: 2
    })}`;
  }

  function formatDateTime(iso) {
    if (!iso) return "";
    const d = new Date(iso);
    return d.toLocaleString("es-AR", {
      day: "2-digit",
      month: "2-digit",
      year: "numeric",
      hour: "2-digit",
      minute: "2-digit"
    });
  }

  function formatShortDate(dateStr) {
    if (!dateStr) return "";
    const [y, m, d] = dateStr.split("-");
    return `${d}/${m}/${y}`;
  }

  function showToast(message) {
    const container = document.getElementById("toastContainer");
    const el = document.createElement("div");
    el.className = "toast";
    el.textContent = message;
    container.appendChild(el);
    setTimeout(() => {
      el.remove();
    }, 2800);
  }

  function persistAndRender() {
    S.saveState(state);
    renderAll();
  }

  // ==================== TEMA Y NAVEGACIÓN ====================
  function applyTheme() {
    document.body.classList.toggle("dark", state.theme === "dark");
  }

  function switchTab(tabName) {
    ui.activeTab = tabName;
    document.querySelectorAll(".nav-btn").forEach((btn) => {
      const isActive = btn.dataset.tab === tabName;
      btn.classList.toggle("active", isActive);
      btn.setAttribute("aria-selected", String(isActive));
    });
    document.querySelectorAll(".tab-panel").forEach((panel) => {
      panel.classList.toggle("active", panel.id === `tab-${tabName}`);
    });

    const titles = {
      menu: ["Menú y Comandas", "Personaliza productos, arma comandas y registra ventas al instante."],
      lista: ["Lista de Usuarios", "Lleva el registro de tus clientes y sus anotaciones personalizadas."],
      finanzas: ["Ganancias y Presupuesto", "Controla ingresos, gastos del día e históricos, y administra tu presupuesto."]
    };
    const [title, subtitle] = titles[tabName] || titles.menu;
    document.getElementById("pageTitle").textContent = title;
    document.getElementById("pageSubtitle").textContent = subtitle;
  }

  // ==================== MODAL ====================
  function openModal(title, htmlContent, wide = false) {
    const overlay = document.getElementById("modalOverlay");
    const dialog = document.getElementById("modalDialog");
    document.getElementById("modalTitle").textContent = title;
    const body = document.getElementById("modalBody");
    body.innerHTML = htmlContent;
    dialog.classList.toggle("wide", Boolean(wide));
    overlay.classList.remove("hidden");
    return body;
  }

  function closeModal() {
    document.getElementById("modalOverlay").classList.add("hidden");
    document.getElementById("modalBody").innerHTML = "";
  }

  // ==================== RENDER GLOBAL ====================
  function renderAll() {
    applyTheme();
    renderHeaderDate();
    renderSidebarSummary();
    renderMenuSection();
    renderOrderPanel();
    renderUsersSection();
    renderFinanceSection();
  }

  function renderHeaderDate() {
    const now = new Date();
    const text = now.toLocaleDateString("es-AR", {
      weekday: "long",
      day: "numeric",
      month: "long",
      year: "numeric"
    });
    document.getElementById("currentDateBadge").textContent = `📅 ${text.charAt(0).toUpperCase() + text.slice(1)}`;
  }

  function renderSidebarSummary() {
    const today = S.toLocalDateStr(new Date());
    const todayTx = state.transactions.filter((t) => t.date === today);
    const inc = todayTx.filter((t) => t.type === "ingreso").reduce((a, b) => a + b.amount, 0);
    const exp = todayTx.filter((t) => t.type === "gasto").reduce((a, b) => a + b.amount, 0);
    const net = inc - exp;
    const todayOrders = state.orders.filter((o) => o.date === today && o.status === "pagada").length;

    const netEl = document.getElementById("sidebarTodayNet");
    netEl.textContent = formatMoney(net);
    netEl.style.color = net >= 0 ? "var(--success)" : "var(--danger)";
    document.getElementById("sidebarTodayOrders").textContent = String(todayOrders);
  }

  // ==================== SECCIÓN 1: MENÚ Y COMANDAS ====================
  function getIngredientById(id) {
    return state.options.ingredients.find((i) => i.id === id);
  }

  function renderMenuSection() {
    const grid = document.getElementById("menuGrid");
    const query = ui.menuSearch.trim().toLowerCase();

    const filtered = state.products.filter((p) => {
      if (ui.menuCategory !== "todos" && p.category !== ui.menuCategory) return false;
      if (query) {
        const hay = `${p.name} ${p.description} ${CATEGORY_LABELS[p.category] || ""}`.toLowerCase();
        if (!hay.includes(query)) return false;
      }
      return true;
    });

    if (filtered.length === 0) {
      grid.innerHTML = `
        <div class="empty-state" style="grid-column: 1 / -1;">
          <p><strong>No hay productos en esta vista.</strong></p>
          <p class="small">Puedes crear un producto nuevo con el botón "+ Nuevo producto".</p>
        </div>
      `;
      return;
    }

    grid.innerHTML = filtered
      .map((p) => {
        const ingNames = (p.ingredients || [])
          .map((id) => getIngredientById(id)?.name)
          .filter(Boolean);
        const chipsHtml = ingNames.slice(0, 4).map((n) => `<span class="chip">${escapeHtml(n)}</span>`).join("");
        const moreCount = ingNames.length > 4 ? `<span class="chip">+${ingNames.length - 4}</span>` : "";
        const comboTag = p.includesDrink ? `<span class="chip">🥤 Incluye bebida</span>` : "";
        const statusTag = p.active === false ? `<span class="badge">Pausado</span>` : "";

        return `
          <article class="product-card ${p.active === false ? "inactive" : ""}" data-action="customize" data-id="${escapeHtml(p.id)}">
            <div class="product-card-top">
              <span class="badge badge-${escapeHtml(p.category)}">${escapeHtml(CATEGORY_LABELS[p.category] || p.category)}</span>
              <span class="product-price">${formatMoney(p.price)}</span>
            </div>
            <div>
              <h3 class="product-title">${escapeHtml(p.name)} ${statusTag}</h3>
              <p class="product-desc">${escapeHtml(p.description || "Sin descripción")}</p>
            </div>
            <div class="product-chips">
              ${comboTag}
              ${chipsHtml}
              ${moreCount}
            </div>
            <div class="product-card-actions">
              <button class="btn btn-primary btn-xs" data-action="customize" data-id="${escapeHtml(p.id)}">Personalizar</button>
              <div>
                <button class="btn btn-ghost btn-xs" data-action="edit-product" data-id="${escapeHtml(p.id)}" title="Editar producto">✏️</button>
                <button class="btn btn-danger-ghost btn-xs" data-action="delete-product" data-id="${escapeHtml(p.id)}" title="Eliminar producto">🗑️</button>
              </div>
            </div>
          </article>
        `;
      })
      .join("");
  }

  function openProductCustomizer(productId) {
    const product = state.products.find((p) => p.id === productId);
    if (!product) return;
    if (product.active === false) {
      showToast("Este producto está pausado. Edítalo para activarlo.");
      return;
    }

    // Estado local del modal de personalización
    let qty = 1;
    // Ingredientes: los del producto vienen marcados por defecto; otros globales disponibles desmarcados
    const baseIngSet = new Set(product.ingredients || []);
    const removedIngIds = new Set();
    const addedIngIds = new Set();
    const selectedExtraIds = new Set();
    let selectedDrinkId = product.includesDrink && state.options.drinks[0] ? state.options.drinks[0].id : "";
    let customNote = "";

    function computeUnitPrice() {
      let total = Number(product.price) || 0;
      selectedExtraIds.forEach((eid) => {
        const ext = state.options.extras.find((e) => e.id === eid);
        if (ext) total += Number(ext.price) || 0;
      });
      if (selectedDrinkId) {
        const drk = state.options.drinks.find((d) => d.id === selectedDrinkId);
        if (drk) {
          total += product.includesDrink ? (Number(drk.comboExtra) || 0) : (Number(drk.price) || 0);
        }
      }
      return total;
    }

    function renderCustomizerBody() {
      const prevScroll = document.getElementById("modalBody")?.scrollTop || 0;
      const unitPrice = computeUnitPrice();
      const lineTotal = unitPrice * qty;

      // Separar ingredientes del producto y otros ingredientes globales
      const productIngredients = state.options.ingredients.filter((i) => baseIngSet.has(i.id));
      const optionalIngredients = state.options.ingredients.filter((i) => !baseIngSet.has(i.id));

      const baseIngHtml = productIngredients.length
        ? productIngredients
            .map((ing) => {
              const checked = !removedIngIds.has(ing.id);
              return `
                <label class="option-check">
                  <span class="option-check-left">
                    <input type="checkbox" data-role="base-ing" value="${escapeHtml(ing.id)}" ${checked ? "checked" : ""} />
                    <span>${escapeHtml(ing.name)}</span>
                  </span>
                  <span class="small muted">${checked ? "Incluido" : "Sin esto"}</span>
                </label>
              `;
            })
            .join("")
        : `<p class="small muted">Este producto no tiene ingredientes base configurados.</p>`;

      const extraIngHtml = optionalIngredients.length
        ? optionalIngredients
            .map((ing) => {
              const checked = addedIngIds.has(ing.id);
              return `
                <label class="option-check">
                  <span class="option-check-left">
                    <input type="checkbox" data-role="opt-ing" value="${escapeHtml(ing.id)}" ${checked ? "checked" : ""} />
                    <span>+ ${escapeHtml(ing.name)}</span>
                  </span>
                  <span class="small muted">Sin cargo</span>
                </label>
              `;
            })
            .join("")
        : "";

      const extrasHtml = state.options.extras.length
        ? state.options.extras
            .map((ext) => {
              const checked = selectedExtraIds.has(ext.id);
              return `
                <label class="option-check">
                  <span class="option-check-left">
                    <input type="checkbox" data-role="extra" value="${escapeHtml(ext.id)}" ${checked ? "checked" : ""} />
                    <span>${escapeHtml(ext.name)}</span>
                  </span>
                  <strong>+${formatMoney(ext.price)}</strong>
                </label>
              `;
            })
            .join("")
        : `<p class="small muted">No hay extras creados todavía.</p>`;

      const drinksSectionHtml =
        product.category === "bebida"
          ? ""
          : `
            <div class="customizer-section">
              <div class="customizer-section-head">
                <strong>🥤 ${product.includesDrink ? "Bebida incluida en el combo (elige una)" : "Agregar bebida"}</strong>
                <span class="small muted">${product.includesDrink ? "Precio de combo" : "Precio adicional"}</span>
              </div>
              <div class="option-list">
                ${
                  product.includesDrink
                    ? ""
                    : `
                  <label class="option-check">
                    <span class="option-check-left">
                      <input type="radio" name="custDrink" value="" ${selectedDrinkId === "" ? "checked" : ""} />
                      <span>Sin bebida</span>
                    </span>
                    <span class="small muted">$0.00</span>
                  </label>
                `
                }
                ${state.options.drinks
                  .map((drk) => {
                    const priceDelta = product.includesDrink ? Number(drk.comboExtra) || 0 : Number(drk.price) || 0;
                    const labelPrice = priceDelta === 0 ? "Incluida" : `+${formatMoney(priceDelta)}`;
                    return `
                      <label class="option-check">
                        <span class="option-check-left">
                          <input type="radio" name="custDrink" value="${escapeHtml(drk.id)}" ${selectedDrinkId === drk.id ? "checked" : ""} />
                          <span>${escapeHtml(drk.name)}</span>
                        </span>
                        <strong>${labelPrice}</strong>
                      </label>
                    `;
                  })
                  .join("")}
              </div>
              <div class="inline-creator">
                <input type="text" id="newQuickDrinkName" class="input" placeholder="Nueva bebida (ej. Sprite 500ml)" />
                <input type="number" id="newQuickDrinkPrice" class="input" style="max-width:110px;" min="0" step="0.1" placeholder="Precio ($)" />
                <button type="button" class="btn btn-secondary btn-sm" id="btnQuickAddDrink">+ Crear bebida</button>
              </div>
            </div>
          `;

      const html = `
        <div class="muted small">${escapeHtml(CATEGORY_LABELS[product.category] || product.category)} • Precio base: <strong>${formatMoney(product.price)}</strong></div>

        <div class="customizer-section">
          <div class="customizer-section-head">
            <strong>🥬 Ingredientes (desmarca para quitar o agrega otros)</strong>
          </div>
          <div class="option-list">${baseIngHtml}${extraIngHtml}</div>
          <div class="inline-creator">
            <input type="text" id="newQuickIngName" class="input" placeholder="Crear nuevo ingrediente (ej. Rúcula)" />
            <button type="button" class="btn btn-secondary btn-sm" id="btnQuickAddIng">+ Crear ingrediente</button>
          </div>
        </div>

        <div class="customizer-section">
          <div class="customizer-section-head">
            <strong>🧀 Extras con cargo</strong>
          </div>
          <div class="option-list">${extrasHtml}</div>
          <div class="inline-creator">
            <input type="text" id="newQuickExtraName" class="input" placeholder="Nuevo extra (ej. Aros de cebolla)" />
            <input type="number" id="newQuickExtraPrice" class="input" style="max-width:110px;" min="0" step="0.1" placeholder="Precio ($)" />
            <button type="button" class="btn btn-secondary btn-sm" id="btnQuickAddExtra">+ Crear extra</button>
          </div>
        </div>

        ${drinksSectionHtml}

        <div class="field">
          <label for="custItemNote">Notas para cocina / preparación</label>
          <input type="text" id="custItemNote" class="input" value="${escapeHtml(customNote)}" placeholder="Ej: Pan bien tostado, cortar al medio..." />
        </div>

        <div class="customizer-footer">
          <div style="display:flex;align-items:center;gap:12px;">
            <span class="small muted">Cantidad:</span>
            <div class="qty-control">
              <button type="button" id="custQtyMinus">−</button>
              <span id="custQtyVal">${qty}</span>
              <button type="button" id="custQtyPlus">+</button>
            </div>
          </div>
          <div style="display:flex;align-items:center;gap:14px;">
            <div style="text-align:right;">
              <div class="small muted">Unitario: ${formatMoney(unitPrice)}</div>
              <strong style="font-size:1.15rem;color:var(--primary);">Total: ${formatMoney(lineTotal)}</strong>
            </div>
            <button type="button" class="btn btn-primary" id="btnConfirmCustomize">Agregar a comanda</button>
          </div>
        </div>
      `;

      const body = openModal(`Personalizar: ${product.name}`, html, true);
      body.scrollTop = prevScroll;

      body.querySelectorAll('input[data-role="base-ing"]').forEach((cb) => {
        cb.addEventListener("change", () => {
          if (cb.checked) removedIngIds.delete(cb.value);
          else removedIngIds.add(cb.value);
          renderCustomizerBody();
        });
      });

      body.querySelectorAll('input[data-role="opt-ing"]').forEach((cb) => {
        cb.addEventListener("change", () => {
          if (cb.checked) addedIngIds.add(cb.value);
          else addedIngIds.delete(cb.value);
          renderCustomizerBody();
        });
      });

      body.querySelectorAll('input[data-role="extra"]').forEach((cb) => {
        cb.addEventListener("change", () => {
          if (cb.checked) selectedExtraIds.add(cb.value);
          else selectedExtraIds.delete(cb.value);
          renderCustomizerBody();
        });
      });

      body.querySelectorAll('input[name="custDrink"]').forEach((rb) => {
        rb.addEventListener("change", () => {
          selectedDrinkId = rb.value;
          renderCustomizerBody();
        });
      });

      const noteInput = body.querySelector("#custItemNote");
      noteInput.addEventListener("input", () => {
        customNote = noteInput.value;
      });

      body.querySelector("#custQtyMinus").addEventListener("click", () => {
        if (qty > 1) {
          qty -= 1;
          renderCustomizerBody();
        }
      });
      body.querySelector("#custQtyPlus").addEventListener("click", () => {
        qty += 1;
        renderCustomizerBody();
      });

      // Creación rápida de opciones desde el mismo modal
      body.querySelector("#btnQuickAddIng").addEventListener("click", () => {
        const name = body.querySelector("#newQuickIngName").value.trim();
        if (!name) return showToast("Escribe el nombre del ingrediente.");
        const newIng = { id: S.uid("ing"), name };
        state.options.ingredients.push(newIng);
        addedIngIds.add(newIng.id);
        S.saveState(state);
        showToast(`Ingrediente "${name}" creado y seleccionado.`);
        renderCustomizerBody();
      });

      body.querySelector("#btnQuickAddExtra").addEventListener("click", () => {
        const name = body.querySelector("#newQuickExtraName").value.trim();
        const price = parseFloat(body.querySelector("#newQuickExtraPrice").value);
        if (!name || Number.isNaN(price) || price < 0) {
          return showToast("Ingresa nombre y precio válido para el extra.");
        }
        const newExt = { id: S.uid("ext"), name, price };
        state.options.extras.push(newExt);
        selectedExtraIds.add(newExt.id);
        S.saveState(state);
        showToast(`Extra "${name}" creado (+${formatMoney(price)}).`);
        renderCustomizerBody();
      });

      const btnQuickDrink = body.querySelector("#btnQuickAddDrink");
      if (btnQuickDrink) {
        btnQuickDrink.addEventListener("click", () => {
          const name = body.querySelector("#newQuickDrinkName").value.trim();
          const price = parseFloat(body.querySelector("#newQuickDrinkPrice").value);
          if (!name || Number.isNaN(price) || price < 0) {
            return showToast("Ingresa nombre y precio válido para la bebida.");
          }
          const newDrk = { id: S.uid("drk"), name, price, comboExtra: 0 };
          state.options.drinks.push(newDrk);
          selectedDrinkId = newDrk.id;
          S.saveState(state);
          showToast(`Bebida "${name}" creada y seleccionada.`);
          renderCustomizerBody();
        });
      }

      body.querySelector("#btnConfirmCustomize").addEventListener("click", () => {
        const removedNames = Array.from(removedIngIds)
          .map((id) => getIngredientById(id)?.name)
          .filter(Boolean);
        const addedIngNames = Array.from(addedIngIds)
          .map((id) => getIngredientById(id)?.name)
          .filter(Boolean);
        const addedExtras = Array.from(selectedExtraIds)
          .map((id) => state.options.extras.find((e) => e.id === id))
          .filter(Boolean)
          .map((e) => ({ name: e.name, price: Number(e.price) || 0 }));

        let selectedDrink = null;
        if (selectedDrinkId) {
          const drk = state.options.drinks.find((d) => d.id === selectedDrinkId);
          if (drk) {
            const drkPrice = product.includesDrink ? Number(drk.comboExtra) || 0 : Number(drk.price) || 0;
            selectedDrink = { name: drk.name, price: drkPrice };
          }
        }

        const finalUnit = computeUnitPrice();
        ui.activeOrderItems.push({
          lineId: S.uid("line"),
          productId: product.id,
          name: product.name,
          category: product.category,
          basePrice: Number(product.price) || 0,
          qty,
          removedIngredients: removedNames,
          addedIngredients: addedIngNames,
          addedExtras,
          selectedDrink,
          note: customNote.trim(),
          unitPrice: finalUnit,
          lineTotal: finalUnit * qty
        });

        closeModal();
        renderOrderPanel();
        showToast(`${product.name} agregado a la comanda.`);
      });
    }

    renderCustomizerBody();
  }

  function openProductFormModal(productId = null) {
    const existing = productId ? state.products.find((p) => p.id === productId) : null;
    const selectedIngs = new Set(existing?.ingredients || []);

    const ingCheckboxes = state.options.ingredients
      .map(
        (ing) => `
        <label class="option-check">
          <span class="option-check-left">
            <input type="checkbox" name="prodIng" value="${escapeHtml(ing.id)}" ${selectedIngs.has(ing.id) ? "checked" : ""} />
            <span>${escapeHtml(ing.name)}</span>
          </span>
        </label>
      `
      )
      .join("");

    const html = `
      <form id="productForm" class="form-grid">
        <div class="form-row-2">
          <div class="field">
            <label for="prodName">Nombre del producto *</label>
            <input id="prodName" class="input" required value="${escapeHtml(existing?.name || "")}" placeholder="Ej: Hamburguesa Especial" />
          </div>
          <div class="field">
            <label for="prodCategory">Categoría *</label>
            <select id="prodCategory" class="input">
              <option value="comida" ${existing?.category === "comida" ? "selected" : ""}>Comida</option>
              <option value="bebida" ${existing?.category === "bebida" ? "selected" : ""}>Bebida</option>
              <option value="combos" ${existing?.category === "combos" ? "selected" : ""}>Combos</option>
            </select>
          </div>
        </div>

        <div class="form-row-2">
          <div class="field">
            <label for="prodPrice">Precio base ($) *</label>
            <input id="prodPrice" type="number" min="0" step="0.05" class="input" required value="${existing ? existing.price : ""}" placeholder="0.00" />
          </div>
          <div class="field">
            <label>Estado y opciones</label>
            <div style="display:flex;gap:14px;padding-top:8px;flex-wrap:wrap;">
              <label style="display:flex;align-items:center;gap:6px;font-size:0.88rem;cursor:pointer;">
                <input type="checkbox" id="prodActive" ${existing?.active !== false ? "checked" : ""} />
                Activo en menú
              </label>
              <label style="display:flex;align-items:center;gap:6px;font-size:0.88rem;cursor:pointer;">
                <input type="checkbox" id="prodIncludesDrink" ${existing?.includesDrink ? "checked" : ""} />
                Incluye bebida (Combo)
              </label>
            </div>
          </div>
        </div>

        <div class="field">
          <label for="prodDesc">Descripción</label>
          <textarea id="prodDesc" class="input" placeholder="Descripción breve del producto...">${escapeHtml(existing?.description || "")}</textarea>
        </div>

        <div class="customizer-section">
          <strong>Ingredientes incluidos por defecto</strong>
          <div class="option-list">${ingCheckboxes || '<span class="small muted">Crea ingredientes en "Opciones globales".</span>'}</div>
        </div>

        <div style="display:flex;justify-content:flex-end;gap:8px;">
          <button type="button" class="btn btn-ghost" id="btnCancelProd">Cancelar</button>
          <button type="submit" class="btn btn-primary">${existing ? "Guardar cambios" : "Crear producto"}</button>
        </div>
      </form>
    `;

    const body = openModal(existing ? `Editar: ${existing.name}` : "Nuevo producto del menú", html, true);
    const catSelect = body.querySelector("#prodCategory");
    const incDrinkCb = body.querySelector("#prodIncludesDrink");
    catSelect.addEventListener("change", () => {
      if (catSelect.value === "combos" && !existing) incDrinkCb.checked = true;
      if (catSelect.value === "bebida") incDrinkCb.checked = false;
    });

    body.querySelector("#btnCancelProd").addEventListener("click", closeModal);
    body.querySelector("#productForm").addEventListener("submit", (e) => {
      e.preventDefault();
      const name = body.querySelector("#prodName").value.trim();
      const category = catSelect.value;
      const price = parseFloat(body.querySelector("#prodPrice").value);
      const description = body.querySelector("#prodDesc").value.trim();
      const active = body.querySelector("#prodActive").checked;
      const includesDrink = incDrinkCb.checked;
      const ingredients = Array.from(body.querySelectorAll('input[name="prodIng"]:checked')).map((el) => el.value);

      if (!name || Number.isNaN(price) || price < 0) {
        return showToast("Completa nombre y precio válido.");
      }

      if (existing) {
        Object.assign(existing, { name, category, price, description, active, includesDrink, ingredients });
        showToast("Producto actualizado.");
      } else {
        state.products.push({
          id: S.uid("prod"),
          name,
          category,
          price,
          description,
          active,
          includesDrink,
          ingredients
        });
        showToast("Producto creado en el menú.");
      }
      closeModal();
      persistAndRender();
    });
  }

  function openGlobalOptionsModal() {
    function renderOptionsContent() {
      const prevScroll = document.getElementById("modalBody")?.scrollTop || 0;
      const ingRows = state.options.ingredients
        .map(
          (i) => `
          <div style="display:flex;justify-content:space-between;align-items:center;padding:6px 10px;border:1px solid var(--border);border-radius:8px;background:var(--surface);">
            <span>${escapeHtml(i.name)}</span>
            <button class="btn btn-danger-ghost btn-xs" data-del-opt="ingredients" data-id="${escapeHtml(i.id)}">Eliminar</button>
          </div>
        `
        )
        .join("");

      const extRows = state.options.extras
        .map(
          (e) => `
          <div style="display:flex;justify-content:space-between;align-items:center;padding:6px 10px;border:1px solid var(--border);border-radius:8px;background:var(--surface);gap:8px;">
            <span>${escapeHtml(e.name)} <strong>(+${formatMoney(e.price)})</strong></span>
            <button class="btn btn-danger-ghost btn-xs" data-del-opt="extras" data-id="${escapeHtml(e.id)}">Eliminar</button>
          </div>
        `
        )
        .join("");

      const drkRows = state.options.drinks
        .map(
          (d) => `
          <div style="display:flex;justify-content:space-between;align-items:center;padding:6px 10px;border:1px solid var(--border);border-radius:8px;background:var(--surface);gap:8px;">
            <span>${escapeHtml(d.name)} <span class="small muted">(Suelta: ${formatMoney(d.price)} | Combo: +${formatMoney(d.comboExtra)})</span></span>
            <button class="btn btn-danger-ghost btn-xs" data-del-opt="drinks" data-id="${escapeHtml(d.id)}">Eliminar</button>
          </div>
        `
        )
        .join("");

      const html = `
        <div class="customizer-section">
          <strong>🥬 Ingredientes disponibles</strong>
          <div style="display:grid;gap:6px;max-height:170px;overflow-y:auto;">${ingRows || '<span class="small muted">Sin ingredientes.</span>'}</div>
          <div class="inline-creator">
            <input type="text" id="optIngName" class="input" placeholder="Nombre del ingrediente" />
            <button class="btn btn-primary btn-sm" id="btnAddOptIng">+ Agregar</button>
          </div>
        </div>

        <div class="customizer-section">
          <strong>🧀 Extras disponibles</strong>
          <div style="display:grid;gap:6px;max-height:170px;overflow-y:auto;">${extRows || '<span class="small muted">Sin extras.</span>'}</div>
          <div class="inline-creator">
            <input type="text" id="optExtName" class="input" placeholder="Nombre del extra" />
            <input type="number" id="optExtPrice" class="input" style="max-width:120px;" min="0" step="0.1" placeholder="Precio ($)" />
            <button class="btn btn-primary btn-sm" id="btnAddOptExt">+ Agregar</button>
          </div>
        </div>

        <div class="customizer-section">
          <strong>🥤 Opciones de bebida (para comidas y combos)</strong>
          <div style="display:grid;gap:6px;max-height:170px;overflow-y:auto;">${drkRows || '<span class="small muted">Sin bebidas.</span>'}</div>
          <div class="inline-creator">
            <input type="text" id="optDrkName" class="input" placeholder="Nombre bebida" />
            <input type="number" id="optDrkPrice" class="input" style="max-width:110px;" min="0" step="0.1" placeholder="Suelta ($)" />
            <input type="number" id="optDrkCombo" class="input" style="max-width:120px;" min="0" step="0.1" placeholder="Extra combo ($)" value="0" />
            <button class="btn btn-primary btn-sm" id="btnAddOptDrk">+ Agregar</button>
          </div>
        </div>
      `;

      const body = openModal("Personalizar opciones globales del menú", html, true);
      body.scrollTop = prevScroll;

      body.querySelectorAll("[data-del-opt]").forEach((btn) => {
        btn.addEventListener("click", () => {
          const group = btn.dataset.delOpt;
          const id = btn.dataset.id;
          state.options[group] = state.options[group].filter((item) => item.id !== id);
          S.saveState(state);
          renderMenuSection();
          renderOptionsContent();
        });
      });

      body.querySelector("#btnAddOptIng").addEventListener("click", () => {
        const name = body.querySelector("#optIngName").value.trim();
        if (!name) return showToast("Ingresa el nombre del ingrediente.");
        state.options.ingredients.push({ id: S.uid("ing"), name });
        S.saveState(state);
        renderOptionsContent();
      });

      body.querySelector("#btnAddOptExt").addEventListener("click", () => {
        const name = body.querySelector("#optExtName").value.trim();
        const price = parseFloat(body.querySelector("#optExtPrice").value);
        if (!name || Number.isNaN(price) || price < 0) return showToast("Ingresa nombre y precio.");
        state.options.extras.push({ id: S.uid("ext"), name, price });
        S.saveState(state);
        renderOptionsContent();
      });

      body.querySelector("#btnAddOptDrk").addEventListener("click", () => {
        const name = body.querySelector("#optDrkName").value.trim();
        const price = parseFloat(body.querySelector("#optDrkPrice").value);
        const comboExtra = parseFloat(body.querySelector("#optDrkCombo").value) || 0;
        if (!name || Number.isNaN(price) || price < 0) return showToast("Ingresa nombre y precio válido.");
        state.options.drinks.push({ id: S.uid("drk"), name, price, comboExtra });
        S.saveState(state);
        renderOptionsContent();
      });
    }

    renderOptionsContent();
  }

  function renderOrderPanel() {
    document.getElementById("orderNumberPreview").textContent = `Comanda #${state.nextOrderSeq}`;

    // Sincronizar select de usuarios
    const custSelect = document.getElementById("orderCustomerSelect");
    const prevVal = custSelect.value;
    custSelect.innerHTML =
      `<option value="">Cliente de paso / Mostrador</option>` +
      state.users
        .map((u) => `<option value="${escapeHtml(u.id)}">${escapeHtml(u.name)} (${escapeHtml(u.tag)})</option>`)
        .join("");
    if (state.users.some((u) => u.id === prevVal)) custSelect.value = prevVal;

    const list = document.getElementById("orderItemsList");
    if (ui.activeOrderItems.length === 0) {
      list.innerHTML = `
        <div class="empty-state">
          <p class="small">La comanda está vacía.</p>
          <p class="small">Haz clic en cualquier producto del menú para elegir ingredientes, extras y bebidas.</p>
        </div>
      `;
    } else {
      list.innerHTML = ui.activeOrderItems
        .map((item) => {
          const mods = [];
          if (item.removedIngredients?.length) mods.push(`Sin: ${item.removedIngredients.join(", ")}`);
          if (item.addedIngredients?.length) mods.push(`+ ${item.addedIngredients.join(", ")}`);
          if (item.addedExtras?.length) {
            mods.push(`Extras: ${item.addedExtras.map((e) => `${e.name} (+${formatMoney(e.price)})`).join(", ")}`);
          }
          if (item.selectedDrink) {
            const dPrice = item.selectedDrink.price > 0 ? ` (+${formatMoney(item.selectedDrink.price)})` : " (Incluida)";
            mods.push(`Bebida: ${item.selectedDrink.name}${dPrice}`);
          }
          if (item.note) mods.push(`Nota: ${item.note}`);

          return `
            <div class="order-item">
              <div class="order-item-head">
                <strong>${escapeHtml(item.name)}</strong>
                <strong>${formatMoney(item.lineTotal)}</strong>
              </div>
              ${mods.length ? `<div class="order-item-mods">${mods.map((m) => `<span>• ${escapeHtml(m)}</span>`).join("")}</div>` : ""}
              <div class="order-item-controls">
                <div class="qty-control">
                  <button data-order-qty="-1" data-line="${escapeHtml(item.lineId)}">−</button>
                  <span>${item.qty}</span>
                  <button data-order-qty="1" data-line="${escapeHtml(item.lineId)}">+</button>
                </div>
                <button class="btn btn-danger-ghost btn-xs" data-order-remove="${escapeHtml(item.lineId)}">Quitar</button>
              </div>
            </div>
          `;
        })
        .join("");
    }

    updateOrderTotals();
  }

  function updateOrderTotals() {
    const subtotal = ui.activeOrderItems.reduce((sum, i) => sum + i.lineTotal, 0);
    const discountInput = document.getElementById("orderDiscountInput");
    let discount = Math.max(0, parseFloat(discountInput.value) || 0);
    if (discount > subtotal) discount = subtotal;
    const total = Math.max(0, subtotal - discount);

    document.getElementById("orderSubtotal").textContent = formatMoney(subtotal);
    document.getElementById("orderTotal").textContent = formatMoney(total);
    return { subtotal, discount, total };
  }

  function checkoutActiveOrder() {
    if (ui.activeOrderItems.length === 0) {
      return showToast("Agrega al menos un producto antes de generar la comanda.");
    }
    const { subtotal, discount, total } = updateOrderTotals();
    const customerId = document.getElementById("orderCustomerSelect").value;
    const userObj = state.users.find((u) => u.id === customerId);
    const customerName = userObj ? userObj.name : "Cliente de paso";
    const tableNote = document.getElementById("orderTableNote").value.trim();
    const paymentMethod = document.getElementById("orderPaymentMethod").value;

    const now = new Date();
    const today = S.toLocalDateStr(now);
    const orderNumber = state.nextOrderSeq;
    state.nextOrderSeq += 1;

    const newOrder = {
      id: S.uid("ord"),
      number: orderNumber,
      date: today,
      createdAt: now.toISOString(),
      customerId: customerId || "",
      customerName,
      tableNote,
      items: ui.activeOrderItems.map((i) => ({ ...i })),
      subtotal,
      discount,
      total,
      paymentMethod,
      status: "pagada"
    };

    state.orders.unshift(newOrder);

    // Registrar ingreso automático en Ganancias
    const refText = tableNote ? ` (${tableNote})` : "";
    state.transactions.unshift({
      id: S.uid("tx"),
      type: "ingreso",
      source: "comanda",
      orderId: newOrder.id,
      date: today,
      createdAt: now.toISOString(),
      category: "Ventas Menú",
      description: `Comanda #${orderNumber} — ${customerName}${refText} [${paymentMethod}]`,
      amount: total
    });

    ui.activeOrderItems = [];
    document.getElementById("orderDiscountInput").value = "0";
    document.getElementById("orderTableNote").value = "";
    persistAndRender();
    showOrderTicketModal(newOrder);
    showToast(`Comanda #${orderNumber} cobrada (${formatMoney(total)}).`);
  }

  function showOrderTicketModal(order) {
    const itemsHtml = order.items
      .map((i) => {
        const details = [];
        if (i.removedIngredients?.length) details.push(`Sin: ${i.removedIngredients.join(", ")}`);
        if (i.addedIngredients?.length) details.push(`+ ${i.addedIngredients.join(", ")}`);
        if (i.addedExtras?.length) details.push(`Extras: ${i.addedExtras.map((e) => e.name).join(", ")}`);
        if (i.selectedDrink) details.push(`Bebida: ${i.selectedDrink.name}`);
        if (i.note) details.push(`Nota: ${i.note}`);
        return `
          <div style="border-bottom:1px dashed var(--border);padding:6px 0;">
            <div style="display:flex;justify-content:space-between;">
              <span>${i.qty}x ${escapeHtml(i.name)}</span>
              <strong>${formatMoney(i.lineTotal)}</strong>
            </div>
            ${details.length ? `<div class="small muted">${escapeHtml(details.join(" | "))}</div>` : ""}
          </div>
        `;
      })
      .join("");

    const html = `
      <div class="ticket-box">
        <div style="text-align:center;">
          <strong style="font-size:1.1rem;">GULALA — COMANDA #${order.number}</strong>
          <div class="small muted">${formatDateTime(order.createdAt)}</div>
        </div>
        <div>
          <div>Cliente: <strong>${escapeHtml(order.customerName)}</strong></div>
          ${order.tableNote ? `<div>Referencia: ${escapeHtml(order.tableNote)}</div>` : ""}
          <div>Pago: ${escapeHtml(order.paymentMethod)} • Estado: ${escapeHtml(order.status.toUpperCase())}</div>
        </div>
        <div>${itemsHtml}</div>
        <div style="display:grid;gap:4px;">
          <div style="display:flex;justify-content:space-between;"><span>Subtotal</span><span>${formatMoney(order.subtotal)}</span></div>
          ${order.discount > 0 ? `<div style="display:flex;justify-content:space-between;"><span>Descuento</span><span>-${formatMoney(order.discount)}</span></div>` : ""}
          <div style="display:flex;justify-content:space-between;font-size:1.08rem;"><strong>TOTAL</strong><strong>${formatMoney(order.total)}</strong></div>
        </div>
      </div>
      <div class="no-print" style="display:flex;justify-content:flex-end;gap:8px;">
        <button class="btn btn-secondary" id="btnPrintTicket">🖨️ Imprimir</button>
        <button class="btn btn-primary" id="btnCloseTicket">Listo</button>
      </div>
    `;
    const body = openModal(`Ticket Comanda #${order.number}`, html);
    body.querySelector("#btnPrintTicket").addEventListener("click", () => window.print());
    body.querySelector("#btnCloseTicket").addEventListener("click", closeModal);
  }

  function openRecentOrdersModal() {
    const today = S.toLocalDateStr(new Date());
    const todayOrders = state.orders.filter((o) => o.date === today);

    const rows = todayOrders.length
      ? todayOrders
          .map(
            (o) => `
          <div style="display:flex;justify-content:space-between;align-items:center;padding:10px;border:1px solid var(--border);border-radius:10px;background:var(--surface-alt);gap:10px;flex-wrap:wrap;">
            <div>
              <strong>Comanda #${o.number}</strong> — ${escapeHtml(o.customerName)}
              ${o.tableNote ? `<span class="badge">${escapeHtml(o.tableNote)}</span>` : ""}
              <span class="badge">${escapeHtml(o.status)}</span>
              <div class="small muted">${formatDateTime(o.createdAt)} • ${escapeHtml(o.paymentMethod)} • ${o.items.length} ítem(s)</div>
            </div>
            <div style="display:flex;align-items:center;gap:8px;">
              <strong>${formatMoney(o.total)}</strong>
              <button class="btn btn-secondary btn-xs" data-view-ticket="${escapeHtml(o.id)}">Ticket</button>
              ${
                o.status === "pagada"
                  ? `<button class="btn btn-danger-ghost btn-xs" data-void-order="${escapeHtml(o.id)}">Anular</button>`
                  : ""
              }
            </div>
          </div>
        `
          )
          .join("")
      : `<div class="empty-state">No hay comandas registradas hoy todavía.</div>`;

    const body = openModal("Comandas de hoy", `<div style="display:grid;gap:10px;">${rows}</div>`, true);
    body.querySelectorAll("[data-view-ticket]").forEach((btn) => {
      btn.addEventListener("click", () => {
        const ord = state.orders.find((o) => o.id === btn.dataset.viewTicket);
        if (ord) showOrderTicketModal(ord);
      });
    });
    body.querySelectorAll("[data-void-order]").forEach((btn) => {
      btn.addEventListener("click", () => {
        const ord = state.orders.find((o) => o.id === btn.dataset.voidOrder);
        if (!ord || !confirm(`¿Anular la Comanda #${ord.number}? También se quitará su ingreso de Ganancias.`)) return;
        ord.status = "anulada";
        state.transactions = state.transactions.filter((t) => t.orderId !== ord.id);
        persistAndRender();
        openRecentOrdersModal();
        showToast(`Comanda #${ord.number} anulada.`);
      });
    });
  }

  // ==================== SECCIÓN 2: LISTA DE USUARIOS ====================
  function renderUsersSection() {
    const query = ui.userSearch.trim().toLowerCase();
    const filtered = state.users.filter((u) => {
      if (ui.userTag !== "todos" && u.tag !== ui.userTag) return false;
      if (query) {
        const notesText = (u.notes || []).map((n) => `${n.category} ${n.text}`).join(" ");
        const hay = `${u.name} ${u.phone} ${u.email} ${u.tag} ${notesText}`.toLowerCase();
        if (!hay.includes(query)) return false;
      }
      return true;
    });

    document.getElementById("usersCountBadge").textContent = String(filtered.length);
    const listEl = document.getElementById("usersList");

    if (filtered.length === 0) {
      listEl.innerHTML = `<div class="empty-state small">No se encontraron usuarios con ese filtro.</div>`;
    } else {
      listEl.innerHTML = filtered
        .map((u) => {
          const isSelected = u.id === ui.selectedUserId;
          const noteCount = (u.notes || []).length;
          return `
            <div class="user-row ${isSelected ? "active" : ""}" data-user-id="${escapeHtml(u.id)}">
              <div>
                <strong>${escapeHtml(u.name)}</strong>
                <div class="small muted">${escapeHtml(u.phone || u.email || "Sin contacto")}</div>
              </div>
              <div style="text-align:right;display:grid;gap:4px;">
                <span class="badge">${escapeHtml(u.tag || "General")}</span>
                <span class="small muted">${noteCount} nota${noteCount === 1 ? "" : "s"}</span>
              </div>
            </div>
          `;
        })
        .join("");
    }

    renderUserDetail(filtered);
  }

  function renderUserDetail(filteredList) {
    const panel = document.getElementById("userDetailPanel");
    let user = state.users.find((u) => u.id === ui.selectedUserId);
    if (!user && filteredList.length > 0) {
      user = filteredList[0];
      ui.selectedUserId = user.id;
    }

    if (!user) {
      panel.innerHTML = `
        <div class="empty-state">
          <p><strong>Selecciona o crea un usuario</strong></p>
          <p class="small">Aquí podrás ver sus datos, sus pedidos y llevar un historial completo de anotaciones.</p>
        </div>
      `;
      return;
    }

    const userOrders = state.orders.filter((o) => o.customerId === user.id && o.status === "pagada");
    const totalSpent = userOrders.reduce((s, o) => s + o.total, 0);

    const notesHtml = (user.notes || []).length
      ? user.notes
          .map(
            (n) => `
          <article class="note-card">
            <div class="note-card-head">
              <div>
                <span class="badge">${escapeHtml(n.category || "General")}</span>
                <span class="small muted" style="margin-left:6px;">${formatDateTime(n.createdAt)}</span>
              </div>
              <div>
                <button class="btn btn-ghost btn-xs" data-edit-note="${escapeHtml(n.id)}" title="Editar nota">✏️</button>
                <button class="btn btn-danger-ghost btn-xs" data-del-note="${escapeHtml(n.id)}" title="Eliminar nota">🗑️</button>
              </div>
            </div>
            <p>${escapeHtml(n.text)}</p>
          </article>
        `
          )
          .join("")
      : `<div class="empty-state small">Este usuario aún no tiene anotaciones.</div>`;

    panel.innerHTML = `
      <div class="user-detail-header">
        <div>
          <h2>${escapeHtml(user.name)} <span class="badge">${escapeHtml(user.tag || "General")}</span></h2>
          <p class="small muted">Registrado el ${formatDateTime(user.createdAt)}</p>
        </div>
        <div style="display:flex;gap:8px;">
          <button class="btn btn-secondary btn-sm" id="btnEditSelectedUser">✏️ Editar datos</button>
          <button class="btn btn-danger-ghost btn-sm" id="btnDeleteSelectedUser">🗑️ Eliminar</button>
        </div>
      </div>

      <div class="user-meta-grid">
        <div class="meta-box">
          <span>Teléfono</span>
          <strong>${escapeHtml(user.phone || "—")}</strong>
        </div>
        <div class="meta-box">
          <span>Email</span>
          <strong>${escapeHtml(user.email || "—")}</strong>
        </div>
        <div class="meta-box">
          <span>Comandas vinculadas</span>
          <strong>${userOrders.length} (${formatMoney(totalSpent)})</strong>
        </div>
      </div>

      <form id="addUserNoteForm" class="note-composer">
        <div style="display:flex;justify-content:space-between;align-items:center;gap:10px;flex-wrap:wrap;">
          <strong>📝 Nueva anotación</strong>
          <select id="newNoteCategory" class="input" style="padding:5px 10px;font-size:0.84rem;">
            <option value="General">General</option>
            <option value="Preferencia / Alergia">Preferencia / Alergia</option>
            <option value="Pedido / Fiado">Pedido / Fiado</option>
            <option value="Seguimiento">Seguimiento</option>
          </select>
        </div>
        <textarea id="newNoteText" class="input" required placeholder="Escribe una anotación sobre este usuario (preferencias, saldo, reservas, comentarios...)"></textarea>
        <div style="display:flex;justify-content:flex-end;">
          <button type="submit" class="btn btn-primary btn-sm">+ Guardar anotación</button>
        </div>
      </form>

      <div style="display:grid;gap:10px;">
        <strong>Historial de anotaciones (${(user.notes || []).length})</strong>
        <div class="notes-timeline">${notesHtml}</div>
      </div>
    `;

    panel.querySelector("#btnEditSelectedUser").addEventListener("click", () => openUserFormModal(user.id));
    panel.querySelector("#btnDeleteSelectedUser").addEventListener("click", () => {
      if (!confirm(`¿Eliminar al usuario "${user.name}" y todas sus anotaciones?`)) return;
      state.users = state.users.filter((u) => u.id !== user.id);
      if (ui.selectedUserId === user.id) ui.selectedUserId = state.users[0]?.id || null;
      persistAndRender();
      showToast("Usuario eliminado.");
    });

    panel.querySelector("#addUserNoteForm").addEventListener("submit", (e) => {
      e.preventDefault();
      const text = panel.querySelector("#newNoteText").value.trim();
      const category = panel.querySelector("#newNoteCategory").value;
      if (!text) return;
      user.notes = user.notes || [];
      user.notes.unshift({
        id: S.uid("note"),
        category,
        text,
        createdAt: new Date().toISOString()
      });
      persistAndRender();
      showToast("Anotación agregada.");
    });

    panel.querySelectorAll("[data-del-note]").forEach((btn) => {
      btn.addEventListener("click", () => {
        user.notes = (user.notes || []).filter((n) => n.id !== btn.dataset.delNote);
        persistAndRender();
        showToast("Anotación eliminada.");
      });
    });

    panel.querySelectorAll("[data-edit-note]").forEach((btn) => {
      btn.addEventListener("click", () => {
        const note = (user.notes || []).find((n) => n.id === btn.dataset.editNote);
        if (!note) return;
        const modalHtml = `
          <form id="editNoteForm" class="form-grid">
            <div class="field">
              <label for="editNoteCat">Categoría</label>
              <select id="editNoteCat" class="input">
                <option ${note.category === "General" ? "selected" : ""}>General</option>
                <option ${note.category === "Preferencia / Alergia" ? "selected" : ""}>Preferencia / Alergia</option>
                <option ${note.category === "Pedido / Fiado" ? "selected" : ""}>Pedido / Fiado</option>
                <option ${note.category === "Seguimiento" ? "selected" : ""}>Seguimiento</option>
              </select>
            </div>
            <div class="field">
              <label for="editNoteBody">Contenido</label>
              <textarea id="editNoteBody" class="input" required>${escapeHtml(note.text)}</textarea>
            </div>
            <div style="display:flex;justify-content:flex-end;gap:8px;">
              <button type="button" class="btn btn-ghost" id="btnCancelEditNote">Cancelar</button>
              <button type="submit" class="btn btn-primary">Guardar</button>
            </div>
          </form>
        `;
        const mBody = openModal("Editar anotación", modalHtml);
        mBody.querySelector("#btnCancelEditNote").addEventListener("click", closeModal);
        mBody.querySelector("#editNoteForm").addEventListener("submit", (ev) => {
          ev.preventDefault();
          const txt = mBody.querySelector("#editNoteBody").value.trim();
          if (!txt) return;
          note.category = mBody.querySelector("#editNoteCat").value;
          note.text = txt;
          closeModal();
          persistAndRender();
          showToast("Anotación actualizada.");
        });
      });
    });
  }

  function openUserFormModal(userId = null) {
    const existing = userId ? state.users.find((u) => u.id === userId) : null;
    const html = `
      <form id="userForm" class="form-grid">
        <div class="form-row-2">
          <div class="field">
            <label for="usrName">Nombre completo *</label>
            <input id="usrName" class="input" required value="${escapeHtml(existing?.name || "")}" placeholder="Ej: Mariana López" />
          </div>
          <div class="field">
            <label for="usrTag">Etiqueta</label>
            <select id="usrTag" class="input">
              <option value="Nuevo" ${existing?.tag === "Nuevo" ? "selected" : ""}>Nuevo</option>
              <option value="Frecuente" ${existing?.tag === "Frecuente" ? "selected" : ""}>Frecuente</option>
              <option value="VIP" ${existing?.tag === "VIP" ? "selected" : ""}>VIP</option>
              <option value="Pendiente" ${existing?.tag === "Pendiente" ? "selected" : ""}>Pendiente</option>
            </select>
          </div>
        </div>
        <div class="form-row-2">
          <div class="field">
            <label for="usrPhone">Teléfono</label>
            <input id="usrPhone" class="input" value="${escapeHtml(existing?.phone || "")}" placeholder="+54 11 ..." />
          </div>
          <div class="field">
            <label for="usrEmail">Email</label>
            <input id="usrEmail" type="email" class="input" value="${escapeHtml(existing?.email || "")}" placeholder="correo@ejemplo.com" />
          </div>
        </div>
        ${
          existing
            ? ""
            : `
          <div class="field">
            <label for="usrInitialNote">Anotación inicial (opcional)</label>
            <textarea id="usrInitialNote" class="input" placeholder="Preferencias, detalles o recordatorios..."></textarea>
          </div>
        `
        }
        <div style="display:flex;justify-content:flex-end;gap:8px;">
          <button type="button" class="btn btn-ghost" id="btnCancelUsr">Cancelar</button>
          <button type="submit" class="btn btn-primary">${existing ? "Guardar cambios" : "Registrar usuario"}</button>
        </div>
      </form>
    `;

    const body = openModal(existing ? `Editar usuario: ${existing.name}` : "Registrar nuevo usuario", html);
    body.querySelector("#btnCancelUsr").addEventListener("click", closeModal);
    body.querySelector("#userForm").addEventListener("submit", (e) => {
      e.preventDefault();
      const name = body.querySelector("#usrName").value.trim();
      const tag = body.querySelector("#usrTag").value;
      const phone = body.querySelector("#usrPhone").value.trim();
      const email = body.querySelector("#usrEmail").value.trim();
      if (!name) return showToast("El nombre es obligatorio.");

      if (existing) {
        Object.assign(existing, { name, tag, phone, email });
        showToast("Datos del usuario actualizados.");
      } else {
        const initNote = body.querySelector("#usrInitialNote").value.trim();
        const newUser = {
          id: S.uid("usr"),
          name,
          phone,
          email,
          tag,
          createdAt: new Date().toISOString(),
          notes: initNote
            ? [{ id: S.uid("note"), category: "General", text: initNote, createdAt: new Date().toISOString() }]
            : []
        };
        state.users.unshift(newUser);
        ui.selectedUserId = newUser.id;
        showToast("Usuario registrado.");
      }
      closeModal();
      persistAndRender();
    });
  }

  // ==================== SECCIÓN 3: GANANCIAS Y PRESUPUESTO ====================
  function getPeriodFilterFn() {
    const todayStr = S.toLocalDateStr(new Date());
    if (ui.financePeriod === "today") {
      return (tx) => tx.date === todayStr;
    }
    if (ui.financePeriod === "custom") {
      return (tx) => tx.date === ui.financeCustomDate;
    }
    if (ui.financePeriod === "week") {
      const start = new Date();
      start.setDate(start.getDate() - 6);
      const startStr = S.toLocalDateStr(start);
      return (tx) => tx.date >= startStr && tx.date <= todayStr;
    }
    if (ui.financePeriod === "month") {
      const monthPrefix = todayStr.slice(0, 7);
      return (tx) => tx.date.startsWith(monthPrefix);
    }
    return () => true; // histórico completo
  }

  function renderFinanceSection() {
    const customDateInput = document.getElementById("financeCustomDate");
    customDateInput.classList.toggle("hidden", ui.financePeriod !== "custom");
    customDateInput.value = ui.financeCustomDate;

    const periodFilter = getPeriodFilterFn();
    const periodTx = state.transactions.filter(periodFilter);

    const incomeTotal = periodTx.filter((t) => t.type === "ingreso").reduce((s, t) => s + t.amount, 0);
    const expenseTotal = periodTx.filter((t) => t.type === "gasto").reduce((s, t) => s + t.amount, 0);
    const netProfit = incomeTotal - expenseTotal;
    const marginPct = incomeTotal > 0 ? Math.round((netProfit / incomeTotal) * 100) : 0;

    // Presupuesto aplicable según período
    const todayStr = S.toLocalDateStr(new Date());
    const monthPrefix = todayStr.slice(0, 7);
    const todayExpenses = state.transactions
      .filter((t) => t.date === todayStr && t.type === "gasto")
      .reduce((s, t) => s + t.amount, 0);
    const monthExpenses = state.transactions
      .filter((t) => t.date.startsWith(monthPrefix) && t.type === "gasto")
      .reduce((s, t) => s + t.amount, 0);

    const isDaily = ui.financePeriod === "today" || ui.financePeriod === "custom";
    const budgetLimit = isDaily ? state.budget.dailyExpenseLimit : state.budget.monthlyExpenseLimit;
    const budgetUsed = isDaily ? expenseTotal : monthExpenses;
    const budgetPct = budgetLimit > 0 ? Math.min(100, Math.round((budgetUsed / budgetLimit) * 100)) : 0;
    const budgetStatusClass = budgetUsed > budgetLimit ? "over" : budgetPct >= 80 ? "warn" : "";
    const budgetRemaining = budgetLimit - budgetUsed;

    const salesCount = periodTx.filter((t) => t.type === "ingreso" && t.source === "comanda").length;

    document.getElementById("financeKpiGrid").innerHTML = `
      <div class="kpi-card">
        <span class="kpi-label">Ingresos del período</span>
        <span class="kpi-value positive">${formatMoney(incomeTotal)}</span>
        <span class="kpi-sub">${salesCount} comanda(s) + ingresos manuales</span>
      </div>
      <div class="kpi-card">
        <span class="kpi-label">Gastos del período</span>
        <span class="kpi-value negative">${formatMoney(expenseTotal)}</span>
        <span class="kpi-sub">Hoy gastado: ${formatMoney(todayExpenses)}</span>
      </div>
      <div class="kpi-card">
        <span class="kpi-label">Ganancia neta</span>
        <span class="kpi-value ${netProfit >= 0 ? "positive" : "negative"}">${formatMoney(netProfit)}</span>
        <span class="kpi-sub">Margen sobre ingresos: ${marginPct}%</span>
      </div>
      <div class="kpi-card">
        <span class="kpi-label">${isDaily ? "Presupuesto de gasto diario" : "Presupuesto de gasto mensual"}</span>
        <span class="kpi-value">${formatMoney(budgetRemaining)}</span>
        <span class="kpi-sub">${budgetRemaining >= 0 ? "Disponible" : "Excedido"} de ${formatMoney(budgetLimit)} (${budgetPct}%)</span>
        <div class="progress-track">
          <div class="progress-fill ${budgetStatusClass}" style="width:${budgetPct}%;"></div>
        </div>
      </div>
    `;

    renderFinanceChart();
    renderBudgetAssistant(periodTx, incomeTotal, expenseTotal, budgetLimit, budgetUsed, isDaily);
    renderMovementsTable(periodTx);
  }

  function renderFinanceChart() {
    const container = document.getElementById("financeChartContainer");
    const todayStr = S.toLocalDateStr(new Date());

    // Construir series según vista: si histórico ("all"), agrupar por mes; si no, últimos 7 días (o mes actual por días recientes)
    let buckets = [];
    if (ui.financePeriod === "all") {
      document.getElementById("chartTitle").textContent = "Histórico mensual: Ingresos vs Gastos";
      document.getElementById("chartSubtitle").textContent = "Resumen acumulado por mes";
      const map = new Map();
      state.transactions.forEach((t) => {
        const key = t.date.slice(0, 7);
        if (!map.has(key)) map.set(key, { key, label: `${key.slice(5, 7)}/${key.slice(2, 4)}`, inc: 0, exp: 0 });
        const b = map.get(key);
        if (t.type === "ingreso") b.inc += t.amount;
        else b.exp += t.amount;
      });
      buckets = Array.from(map.values()).sort((a, b) => a.key.localeCompare(b.key)).slice(-8);
    } else {
      document.getElementById("chartTitle").textContent = "Comparativa diaria (últimos 7 días)";
      document.getElementById("chartSubtitle").textContent = "Ingresos frente a gastos por jornada";
      for (let i = 6; i >= 0; i--) {
        const d = new Date();
        d.setDate(d.getDate() - i);
        const ds = S.toLocalDateStr(d);
        const dayTx = state.transactions.filter((t) => t.date === ds);
        buckets.push({
          key: ds,
          label: ds === todayStr ? "Hoy" : `${ds.slice(8, 10)}/${ds.slice(5, 7)}`,
          inc: dayTx.filter((t) => t.type === "ingreso").reduce((s, t) => s + t.amount, 0),
          exp: dayTx.filter((t) => t.type === "gasto").reduce((s, t) => s + t.amount, 0)
        });
      }
    }

    if (buckets.length === 0) {
      container.innerHTML = `<div class="empty-state small">Sin datos suficientes para graficar.</div>`;
      return;
    }

    const maxVal = Math.max(10, ...buckets.flatMap((b) => [b.inc, b.exp]));
    const width = 560;
    const height = 210;
    const padBottom = 30;
    const padTop = 16;
    const plotH = height - padBottom - padTop;
    const groupW = width / buckets.length;
    const barW = Math.min(24, groupW * 0.28);

    const barsSvg = buckets
      .map((b, idx) => {
        const cx = idx * groupW + groupW / 2;
        const incH = (b.inc / maxVal) * plotH;
        const expH = (b.exp / maxVal) * plotH;
        const incY = padTop + plotH - incH;
        const expY = padTop + plotH - expH;
        return `
          <g>
            <rect x="${cx - barW - 2}" y="${incY}" width="${barW}" height="${Math.max(2, incH)}" rx="4" fill="var(--success)">
              <title>${b.label} Ingresos: ${formatMoney(b.inc)}</title>
            </rect>
            <rect x="${cx + 2}" y="${expY}" width="${barW}" height="${Math.max(2, expH)}" rx="4" fill="var(--danger)">
              <title>${b.label} Gastos: ${formatMoney(b.exp)}</title>
            </rect>
            <text x="${cx}" y="${height - 10}" text-anchor="middle" font-size="11" fill="var(--text-muted)">${escapeHtml(b.label)}</text>
          </g>
        `;
      })
      .join("");

    container.innerHTML = `
      <div class="chart-legend">
        <span><span class="legend-dot" style="background:var(--success);"></span>Ingresos</span>
        <span><span class="legend-dot" style="background:var(--danger);"></span>Gastos</span>
        <span class="muted small" style="margin-left:auto;">Máximo: ${formatMoney(maxVal)}</span>
      </div>
      <svg viewBox="0 0 ${width} ${height}" width="100%" height="210" role="img" aria-label="Gráfico de ingresos y gastos">
        <line x1="0" y1="${padTop + plotH}" x2="${width}" y2="${padTop + plotH}" stroke="var(--border)" stroke-width="1" />
        ${barsSvg}
      </svg>
    `;
  }

  function renderBudgetAssistant(periodTx, incomeTotal, expenseTotal, budgetLimit, budgetUsed, isDaily) {
    const container = document.getElementById("budgetAssistantContainer");

    // Consejos / estado de presupuesto
    const goal = state.budget.dailyIncomeGoal;
    const todayStr = S.toLocalDateStr(new Date());
    const todayIncome = state.transactions
      .filter((t) => t.date === todayStr && t.type === "ingreso")
      .reduce((s, t) => s + t.amount, 0);
    const goalPct = goal > 0 ? Math.min(100, Math.round((todayIncome / goal) * 100)) : 0;

    let alertClass = "alert-ok";
    let alertText = `Tu presupuesto ${isDaily ? "diario" : "mensual"} está bajo control (${formatMoney(budgetUsed)} de ${formatMoney(budgetLimit)}).`;
    if (budgetUsed > budgetLimit) {
      alertClass = "alert-danger";
      alertText = `⚠️ Has superado el límite de presupuesto por ${formatMoney(budgetUsed - budgetLimit)}. Revisa los gastos más altos abajo.`;
    } else if (budgetLimit > 0 && budgetUsed / budgetLimit >= 0.8) {
      alertClass = "alert-warn";
      alertText = `⚡ Estás al ${Math.round((budgetUsed / budgetLimit) * 100)}% del presupuesto asignado. Quedan ${formatMoney(budgetLimit - budgetUsed)}.`;
    }

    // Desglose por categoría de gasto en el período
    const byCat = new Map();
    periodTx
      .filter((t) => t.type === "gasto")
      .forEach((t) => {
        byCat.set(t.category, (byCat.get(t.category) || 0) + t.amount);
      });
    const sortedCats = Array.from(byCat.entries()).sort((a, b) => b[1] - a[1]);

    const catsHtml = sortedCats.length
      ? sortedCats
          .map(([cat, amt]) => {
            const pct = expenseTotal > 0 ? Math.round((amt / expenseTotal) * 100) : 0;
            return `
              <div class="cat-bar-row">
                <div class="cat-bar-head">
                  <span>${escapeHtml(cat)}</span>
                  <strong>${formatMoney(amt)} (${pct}%)</strong>
                </div>
                <div class="progress-track">
                  <div class="progress-fill" style="width:${pct}%;background:var(--primary);"></div>
                </div>
              </div>
            `;
          })
          .join("")
      : `<p class="small muted">Sin gastos registrados en este período.</p>`;

    container.innerHTML = `
      <div class="budget-tip ${alertClass}">${alertText}</div>
      <div>
        <div style="display:flex;justify-content:space-between;font-size:0.85rem;margin-bottom:4px;">
          <span>Meta de ingreso diario (${formatMoney(goal)})</span>
          <strong>${formatMoney(todayIncome)} (${goalPct}%)</strong>
        </div>
        <div class="progress-track">
          <div class="progress-fill" style="width:${goalPct}%;"></div>
        </div>
      </div>
      <div>
        <strong style="font-size:0.88rem;display:block;margin-bottom:8px;">Distribución de gastos del período</strong>
        <div class="category-bars">${catsHtml}</div>
      </div>
    `;
  }

  function renderMovementsTable(periodTx) {
    const query = ui.movementSearch.trim().toLowerCase();
    const filtered = periodTx
      .filter((t) => {
        if (ui.movementType !== "todos" && t.type !== ui.movementType) return false;
        if (query) {
          const hay = `${t.category} ${t.description} ${t.date}`.toLowerCase();
          if (!hay.includes(query)) return false;
        }
        return true;
      })
      .sort((a, b) => (b.createdAt || b.date).localeCompare(a.createdAt || a.date));

    document.getElementById("movementsCountText").textContent = `${filtered.length} movimiento(s)`;
    const tbody = document.getElementById("movementsTableBody");

    if (filtered.length === 0) {
      tbody.innerHTML = `<tr><td colspan="6" style="text-align:center;color:var(--text-muted);padding:24px;">No hay movimientos para mostrar en este filtro.</td></tr>`;
      return;
    }

    tbody.innerHTML = filtered
      .map((t) => {
        const isInc = t.type === "ingreso";
        return `
          <tr>
            <td>${formatShortDate(t.date)} <span class="small muted">${t.createdAt ? new Date(t.createdAt).toLocaleTimeString("es-AR", { hour: "2-digit", minute: "2-digit" }) : ""}</span></td>
            <td><span class="badge ${isInc ? "badge-income" : "badge-expense"}">${isInc ? "Ingreso" : "Gasto"}</span></td>
            <td>${escapeHtml(t.category)}</td>
            <td>${escapeHtml(t.description)} ${t.source === "comanda" ? '<span class="badge">Comanda</span>' : ""}</td>
            <td class="text-right" style="font-weight:700;color:${isInc ? "var(--success)" : "var(--danger)"};">
              ${isInc ? "+" : "-"}${formatMoney(t.amount)}
            </td>
            <td class="text-right">
              ${
                t.source === "manual"
                  ? `<button class="btn btn-danger-ghost btn-xs" data-del-tx="${escapeHtml(t.id)}">Eliminar</button>`
                  : `<span class="small muted">Auto</span>`
              }
            </td>
          </tr>
        `;
      })
      .join("");
  }

  function openTransactionModal(type) {
    const isInc = type === "ingreso";
    const cats = isInc ? INCOME_CATEGORIES : EXPENSE_CATEGORIES;
    const today = S.toLocalDateStr(new Date());

    const html = `
      <form id="txForm" class="form-grid">
        <div class="form-row-2">
          <div class="field">
            <label for="txAmount">Monto ($) *</label>
            <input id="txAmount" type="number" min="0.01" step="0.05" class="input" required placeholder="0.00" />
          </div>
          <div class="field">
            <label for="txDate">Fecha *</label>
            <input id="txDate" type="date" class="input" required value="${today}" />
          </div>
        </div>
        <div class="field">
          <label for="txCategory">Categoría *</label>
          <select id="txCategory" class="input">
            ${cats.map((c) => `<option value="${escapeHtml(c)}">${escapeHtml(c)}</option>`).join("")}
          </select>
        </div>
        <div class="field">
          <label for="txDesc">Concepto / Detalle *</label>
          <input id="txDesc" class="input" required placeholder="${isInc ? "Ej: Catering evento" : "Ej: Compra verduras y carne"}" />
        </div>
        <div style="display:flex;justify-content:flex-end;gap:8px;">
          <button type="button" class="btn btn-ghost" id="btnCancelTx">Cancelar</button>
          <button type="submit" class="btn ${isInc ? "btn-success" : "btn-danger"}">Guardar ${isInc ? "ingreso" : "gasto"}</button>
        </div>
      </form>
    `;

    const body = openModal(isInc ? "Registrar ingreso manual" : "Registrar gasto", html);
    body.querySelector("#btnCancelTx").addEventListener("click", closeModal);
    body.querySelector("#txForm").addEventListener("submit", (e) => {
      e.preventDefault();
      const amount = parseFloat(body.querySelector("#txAmount").value);
      const date = body.querySelector("#txDate").value;
      const category = body.querySelector("#txCategory").value;
      const description = body.querySelector("#txDesc").value.trim();

      if (Number.isNaN(amount) || amount <= 0 || !date || !description) {
        return showToast("Completa todos los campos con un monto válido.");
      }

      const now = new Date();
      const isoDate = date === today ? now.toISOString() : `${date}T12:00:00`;

      state.transactions.unshift({
        id: S.uid("tx"),
        type,
        source: "manual",
        date,
        createdAt: isoDate,
        category,
        description,
        amount
      });

      closeModal();
      persistAndRender();
      showToast(`${isInc ? "Ingreso" : "Gasto"} registrado (${formatMoney(amount)}).`);
    });
  }

  function openBudgetSettingsModal() {
    const html = `
      <form id="budgetForm" class="form-grid">
        <div class="field">
          <label for="bDailyExp">Límite de presupuesto de gasto diario ($)</label>
          <input id="bDailyExp" type="number" min="0" step="1" class="input" required value="${state.budget.dailyExpenseLimit}" />
        </div>
        <div class="field">
          <label for="bMonthlyExp">Límite de presupuesto de gasto mensual ($)</label>
          <input id="bMonthlyExp" type="number" min="0" step="1" class="input" required value="${state.budget.monthlyExpenseLimit}" />
        </div>
        <div class="field">
          <label for="bDailyInc">Meta de ingresos diarios ($)</label>
          <input id="bDailyInc" type="number" min="0" step="1" class="input" required value="${state.budget.dailyIncomeGoal}" />
        </div>
        <div style="display:flex;justify-content:flex-end;gap:8px;">
          <button type="button" class="btn btn-ghost" id="btnCancelBudget">Cancelar</button>
          <button type="submit" class="btn btn-primary">Guardar presupuesto</button>
        </div>
      </form>
    `;
    const body = openModal("Configurar metas y presupuesto", html);
    body.querySelector("#btnCancelBudget").addEventListener("click", closeModal);
    body.querySelector("#budgetForm").addEventListener("submit", (e) => {
      e.preventDefault();
      state.budget.dailyExpenseLimit = Math.max(0, parseFloat(body.querySelector("#bDailyExp").value) || 0);
      state.budget.monthlyExpenseLimit = Math.max(0, parseFloat(body.querySelector("#bMonthlyExp").value) || 0);
      state.budget.dailyIncomeGoal = Math.max(0, parseFloat(body.querySelector("#bDailyInc").value) || 0);
      closeModal();
      persistAndRender();
      showToast("Presupuesto actualizado.");
    });
  }

  // ==================== RESPALDO JSON LOCAL ====================
  function openBackupModal() {
    const html = `
      <p class="small muted">Todos tus datos se guardan automáticamente en este navegador. Además puedes descargar un archivo <code>.json</code> como copia de seguridad o restaurar datos.</p>
      <div style="display:grid;gap:10px;">
        <button class="btn btn-primary" id="btnExportJson">⬇️ Descargar respaldo (.json)</button>
        <label class="btn btn-secondary" style="cursor:pointer;">
          ⬆️ Importar respaldo (.json)
          <input type="file" id="inputImportJson" accept="application/json,.json" class="hidden" />
        </label>
        <hr style="border:none;border-top:1px solid var(--border);width:100%;" />
        <button class="btn btn-secondary" id="btnResetDemo">🔄 Restaurar datos de ejemplo</button>
        <button class="btn btn-danger-ghost" id="btnClearAllData">🗑️ Empezar desde cero (vaciar todo)</button>
      </div>
    `;
    const body = openModal("Respaldo y datos locales", html);

    body.querySelector("#btnExportJson").addEventListener("click", () => {
      const blob = new Blob([JSON.stringify(state, null, 2)], { type: "application/json" });
      const url = URL.createObjectURL(blob);
      const a = document.createElement("a");
      a.href = url;
      a.download = `gulala-respaldo-${S.toLocalDateStr(new Date())}.json`;
      a.click();
      URL.revokeObjectURL(url);
      showToast("Archivo de respaldo descargado.");
    });

    body.querySelector("#inputImportJson").addEventListener("change", (e) => {
      const file = e.target.files?.[0];
      if (!file) return;
      const reader = new FileReader();
      reader.onload = () => {
        try {
          const parsed = JSON.parse(String(reader.result));
          state = S.normalizeState(parsed);
          ui.activeOrderItems = [];
          ui.selectedUserId = state.users[0]?.id || null;
          closeModal();
          persistAndRender();
          showToast("Respaldo importado correctamente.");
        } catch {
          showToast("El archivo JSON no tiene un formato válido.");
        }
      };
      reader.readAsText(file);
    });

    body.querySelector("#btnResetDemo").addEventListener("click", () => {
      if (!confirm("¿Restaurar los datos de ejemplo? Esto reemplazará tus cambios actuales.")) return;
      state = S.resetToSeed();
      ui.activeOrderItems = [];
      ui.selectedUserId = state.users[0]?.id || null;
      closeModal();
      renderAll();
      showToast("Datos de ejemplo restaurados.");
    });

    body.querySelector("#btnClearAllData").addEventListener("click", () => {
      if (!confirm("¿Seguro que quieres borrar todos los productos, usuarios, comandas y movimientos?")) return;
      state = S.createEmptyState();
      ui.activeOrderItems = [];
      ui.selectedUserId = null;
      closeModal();
      renderAll();
      showToast("Base local vaciada.");
    });
  }

  // ==================== EVENTOS GLOBALES ====================
  function bindEvents() {
    // Navegación pestañas
    document.querySelectorAll(".nav-btn").forEach((btn) => {
      btn.addEventListener("click", () => switchTab(btn.dataset.tab));
    });

    // Tema y respaldo
    document.getElementById("btnToggleTheme").addEventListener("click", () => {
      state.theme = state.theme === "dark" ? "light" : "dark";
      persistAndRender();
    });
    document.getElementById("btnBackupModal").addEventListener("click", openBackupModal);

    // Modal cierre
    document.getElementById("modalCloseBtn").addEventListener("click", closeModal);
    document.getElementById("modalOverlay").addEventListener("click", (e) => {
      if (e.target.id === "modalOverlay") closeModal();
    });
    document.addEventListener("keydown", (e) => {
      if (e.key === "Escape") closeModal();
    });

    // Menú filtros y acciones
    document.getElementById("menuCategoryTabs").addEventListener("click", (e) => {
      const btn = e.target.closest("[data-cat]");
      if (!btn) return;
      ui.menuCategory = btn.dataset.cat;
      document.querySelectorAll("#menuCategoryTabs .seg-btn").forEach((b) => b.classList.toggle("active", b === btn));
      renderMenuSection();
    });

    document.getElementById("menuSearchInput").addEventListener("input", (e) => {
      ui.menuSearch = e.target.value;
      renderMenuSection();
    });

    document.getElementById("btnNewProduct").addEventListener("click", () => openProductFormModal());
    document.getElementById("btnManageOptions").addEventListener("click", openGlobalOptionsModal);

    document.getElementById("menuGrid").addEventListener("click", (e) => {
      const actionEl = e.target.closest("[data-action]");
      if (!actionEl) return;
      const action = actionEl.dataset.action;
      const id = actionEl.dataset.id;
      if (action === "edit-product") {
        e.stopPropagation();
        openProductFormModal(id);
      } else if (action === "delete-product") {
        e.stopPropagation();
        const prod = state.products.find((p) => p.id === id);
        if (prod && confirm(`¿Eliminar "${prod.name}" del menú?`)) {
          state.products = state.products.filter((p) => p.id !== id);
          persistAndRender();
          showToast("Producto eliminado.");
        }
      } else if (action === "customize") {
        openProductCustomizer(id);
      }
    });

    // Comanda
    document.getElementById("orderItemsList").addEventListener("click", (e) => {
      const qtyBtn = e.target.closest("[data-order-qty]");
      if (qtyBtn) {
        const lineId = qtyBtn.dataset.line;
        const delta = parseInt(qtyBtn.dataset.orderQty, 10);
        const item = ui.activeOrderItems.find((i) => i.lineId === lineId);
        if (!item) return;
        item.qty += delta;
        if (item.qty <= 0) {
          ui.activeOrderItems = ui.activeOrderItems.filter((i) => i.lineId !== lineId);
        } else {
          item.lineTotal = item.unitPrice * item.qty;
        }
        renderOrderPanel();
        return;
      }

      const remBtn = e.target.closest("[data-order-remove]");
      if (remBtn) {
        ui.activeOrderItems = ui.activeOrderItems.filter((i) => i.lineId !== remBtn.dataset.orderRemove);
        renderOrderPanel();
      }
    });

    document.getElementById("orderDiscountInput").addEventListener("input", updateOrderTotals);
    document.getElementById("btnClearOrder").addEventListener("click", () => {
      ui.activeOrderItems = [];
      document.getElementById("orderDiscountInput").value = "0";
      renderOrderPanel();
    });
    document.getElementById("btnCheckoutOrder").addEventListener("click", checkoutActiveOrder);
    document.getElementById("btnViewRecentOrders").addEventListener("click", openRecentOrdersModal);

    // Lista de usuarios
    document.getElementById("userSearchInput").addEventListener("input", (e) => {
      ui.userSearch = e.target.value;
      renderUsersSection();
    });
    document.getElementById("userTagFilter").addEventListener("change", (e) => {
      ui.userTag = e.target.value;
      renderUsersSection();
    });
    document.getElementById("btnNewUser").addEventListener("click", () => openUserFormModal());
    document.getElementById("usersList").addEventListener("click", (e) => {
      const row = e.target.closest("[data-user-id]");
      if (!row) return;
      ui.selectedUserId = row.dataset.userId;
      renderUsersSection();
    });

    // Finanzas y presupuesto
    document.getElementById("financePeriodTabs").addEventListener("click", (e) => {
      const btn = e.target.closest("[data-period]");
      if (!btn) return;
      ui.financePeriod = btn.dataset.period;
      document.querySelectorAll("#financePeriodTabs .seg-btn").forEach((b) => b.classList.toggle("active", b === btn));
      renderFinanceSection();
    });
    document.getElementById("financeCustomDate").addEventListener("change", (e) => {
      ui.financeCustomDate = e.target.value || S.toLocalDateStr(new Date());
      renderFinanceSection();
    });
    document.getElementById("btnBudgetSettings").addEventListener("click", openBudgetSettingsModal);
    document.getElementById("btnAddIncome").addEventListener("click", () => openTransactionModal("ingreso"));
    document.getElementById("btnAddExpense").addEventListener("click", () => openTransactionModal("gasto"));

    document.getElementById("movementTypeFilter").addEventListener("change", (e) => {
      ui.movementType = e.target.value;
      renderFinanceSection();
    });
    document.getElementById("movementSearchInput").addEventListener("input", (e) => {
      ui.movementSearch = e.target.value;
      renderFinanceSection();
    });

    document.getElementById("movementsTableBody").addEventListener("click", (e) => {
      const delBtn = e.target.closest("[data-del-tx]");
      if (!delBtn) return;
      if (!confirm("¿Eliminar este movimiento manual?")) return;
      state.transactions = state.transactions.filter((t) => t.id !== delBtn.dataset.delTx);
      persistAndRender();
      showToast("Movimiento eliminado.");
    });
  }

  // Inicializar aplicación
  bindEvents();
  renderAll();
})();

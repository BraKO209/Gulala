import base64
import html
import os

from PyQt6.QtPrintSupport import QPrinter, QPrintDialog
from PyQt6.QtGui import (
    QTextDocument, QPageLayout, QPageSize, QPainter, QGuiApplication,
)
from PyQt6.QtCore import QDateTime, QByteArray, QMarginsF, QSizeF

from database.connection import get_connection
from config import (
    PDF_BACKUP_DIR, LOGO_PATH, APP_NAME, APP_SLOGAN,
    COLOR_ORANGE, COLOR_YELLOW, COLOR_CREAM, COLOR_CREAM_LIGHT,
    COLOR_BORDER, COLOR_BORDER_STRONG, COLOR_BROWN, COLOR_BROWN_MUTED,
    COLOR_PELIGRO, COLOR_PELIGRO_SOFT,
    format_money, get_icon_path,
)

# Dimensiones estándar de comandera térmica de 80 mm
ROLLO_ANCHO_MM = 80.0
ROLLO_MARGEN_X_MM = 3.0
ROLLO_MARGEN_Y_MM = 3.0
ROLLO_IMPRIMIBLE_MM = ROLLO_ANCHO_MM - (ROLLO_MARGEN_X_MM * 2)  # 74 mm útiles

# Catálogo de íconos personalizables para comandas y tickets
ICONOS_COMANDA_HEADER = [
    ("holding_burrito", "Mascota con burrito"),
    ("peeking", "Mascota asomándose"),
    ("logo_sombrero", "Logo GULALA sombrero"),
    ("sombrero", "Sombrero mexicano"),
    ("burrito_chili", "Burrito con ají"),
    ("combo", "Mascota comiendo"),
    ("badge_slogan", "Sello GULALA eslogan"),
    ("sparkle_point", "Mascota señalando"),
    ("", "Sin ícono"),
]

ICONOS_COMANDA_ITEMS = [
    ("burrito_cut", "Burrito cortado"),
    ("burrito_chili", "Burrito con ají"),
    ("sombrero", "Sombrero mexicano"),
    ("sparkle_point", "Mascota señalando"),
    ("combo", "Mascota comiendo"),
    ("", "Sin ícono en ítems"),
]

ICONOS_PIE = [
    ("buen_provecho", "¡Buen Provecho!"),
    ("badge_slogan", "GULALA — Hace caso a tu antojo"),
    ("mas_burritos", "Más Burritos"),
    ("clientes", "Mascota pulgar arriba"),
    ("combo", "Mascota con corazón"),
    ("sombrero", "Sombrero mexicano"),
    ("", "Sin sticker de pie"),
]

DEFAULT_ICON_HEADER = "holding_burrito"
DEFAULT_ICON_ITEM = "burrito_cut"
DEFAULT_ICON_PIE = "buen_provecho"

_ICON_B64_CACHE = {}


def cargar_icono_base64(icon_name: str) -> str:
    """Devuelve un ícono PNG de resources/icons/ codificado en base64 (con caché en memoria)."""
    name = (icon_name or "").strip()
    if not name:
        return ""
    if name in _ICON_B64_CACHE:
        return _ICON_B64_CACHE[name]
    path = get_icon_path(name)
    if path and os.path.exists(path):
        try:
            with open(path, "rb") as f:
                data = f.read()
            if data:
                b64 = base64.b64encode(data).decode("ascii")
                _ICON_B64_CACHE[name] = b64
                return b64
        except Exception:
            pass
    return ""


def cargar_logo_base64(logo_bytes_hex=None):
    """
    Devuelve el logo en base64 (MIME png) priorizando LOGO_PATH
    y usando logo_bytes de la BD como respaldo.
    """
    if os.path.exists(LOGO_PATH):
        try:
            with open(LOGO_PATH, "rb") as f:
                data = f.read()
            if data:
                return base64.b64encode(data).decode("ascii")
        except Exception:
            pass
    if logo_bytes_hex:
        try:
            return QByteArray.fromHex(logo_bytes_hex.encode()).toBase64().data().decode("ascii")
        except Exception:
            pass
    return ""


def _img_tag(b64: str, width: int, style: str = "") -> str:
    if not b64:
        return ""
    st = f" style='{style}'" if style else ""
    return f"<img src='data:image/png;base64,{b64}' width='{width}'{st} />"


def construir_html_ticket_cliente(
    pedido,
    order_number,
    nombre_local=APP_NAME,
    texto_header="GULALA - Burritos y Combos",
    texto_pie="¡Gracias por tu compra!",
    logo_b64="",
    fecha_hora=None,
    logo_width=64,
    mostrar_iconos=True,
    icono_item=DEFAULT_ICON_ITEM,
    icono_pie=DEFAULT_ICON_PIE,
):
    """
    Genera el HTML del Ticket de Cliente ajustado a comandera térmica de 80 mm
    (74 mm de ancho imprimible), con paleta oficial GULALA, alto contraste y
    íconos personalizables.
    """
    fecha_txt = fecha_hora or QDateTime.currentDateTime().toString("dd/MM/yyyy hh:mm")
    esc = lambda s: html.escape(str(s or ""))

    item_icon_b64 = cargar_icono_base64(icono_item) if mostrar_iconos else ""
    pie_icon_b64 = cargar_icono_base64(icono_pie) if mostrar_iconos else ""
    sombrero_b64 = cargar_icono_base64("sombrero") if mostrar_iconos else ""

    logo_block = ""
    if logo_b64:
        logo_block = (
            f"<div style='text-align:center; margin-bottom:4px;'>"
            f"{_img_tag(logo_b64, logo_width)}"
            f"</div>"
        )

    cintillo_ico = (
        f"{_img_tag(sombrero_b64, 16, 'vertical-align:middle;')}&nbsp;" if sombrero_b64 else ""
    )

    llamador_txt = str(pedido.get("llamador") or "").strip()
    llamador_meta = ""
    if llamador_txt:
        llamador_meta = (
            f"<tr>"
            f"<td style='color:{COLOR_BROWN_MUTED}; font-size:8.5pt;'><b>Llamador:</b></td>"
            f"<td style='text-align:right; color:{COLOR_ORANGE}; font-size:10pt; font-weight:900;'>N° {esc(llamador_txt)}</td>"
            f"</tr>"
        )

    turno_txt = str(pedido.get("turno_nombre") or "").strip()
    turno_meta = ""
    if turno_txt:
        turno_meta = (
            f"<tr>"
            f"<td style='color:{COLOR_BROWN_MUTED}; font-size:7.5pt;'><b>Turno:</b></td>"
            f"<td style='text-align:right; color:{COLOR_BROWN_MUTED}; font-size:7.5pt;'>{esc(turno_txt)}</td>"
            f"</tr>"
        )

    mp_txt = pedido.get("medio_pago") or "Efectivo"
    split_meta = ""
    if mp_txt == "Efectivo/Transferencia":
        ef_v = int(pedido.get("monto_efectivo") or 0)
        tr_v = int(pedido.get("monto_transferencia") or 0)
        split_meta = (
            f"<tr>"
            f"<td colspan='2' style='text-align:right; color:{COLOR_BROWN_MUTED}; font-size:7.5pt; font-weight:bold;'>"
            f"Ef.: {format_money(ef_v)} &nbsp;|&nbsp; Transf.: {format_money(tr_v)}</td>"
            f"</tr>"
        )

    delivery_meta = ""
    if (pedido.get("km_delivery") or 0) > 0:
        delivery_meta = (
            f"<tr>"
            f"<td style='color:{COLOR_BROWN_MUTED}; font-size:8pt;'><b>Delivery:</b></td>"
            f"<td style='text-align:right; color:{COLOR_BROWN}; font-size:8pt; font-weight:bold;'>{pedido['km_delivery']:g} km</td>"
            f"</tr>"
        )

    item_rows = []
    for it in pedido.get("items", []):
        nombre = it.get("nombre", "")
        if it.get("opcion_proteina"):
            nombre += f" ({it['opcion_proteina']})"
        qty = it.get("qty", 1)
        line_total = format_money(it.get("line_total", 0))

        item_prefix = (
            f"{_img_tag(item_icon_b64, 14, 'vertical-align:middle;')}&nbsp;" if item_icon_b64 else ""
        )

        item_rows.append(
            f"<tr>"
            f"<td style='padding:4px 2px 2px 0; color:{COLOR_BROWN}; font-size:8.5pt; font-weight:bold; border-top:1px solid {COLOR_BORDER};'>"
            f"{item_prefix}{esc(nombre)}</td>"
            f"<td style='padding:4px 3px 2px 3px; text-align:center; color:{COLOR_BROWN}; font-size:8.5pt; border-top:1px solid {COLOR_BORDER};'>x{qty}</td>"
            f"<td style='padding:4px 0 2px 3px; text-align:right; color:{COLOR_BROWN}; font-size:8.5pt; font-weight:bold; border-top:1px solid {COLOR_BORDER};'>{line_total}</td>"
            f"</tr>"
        )

        detalles = []
        if it.get("excluded_ingredient_names"):
            detalles.append(f"Sin: {', '.join(it['excluded_ingredient_names'])}")
        if it.get("added_ingredient_names"):
            detalles.append(f"+ {', '.join(it['added_ingredient_names'])}")
        if it.get("side_nombre"):
            detalles.append(f"Acomp.: {it['side_nombre']}")
        if it.get("drink_nombre"):
            detalles.append(f"Bebida: {it['drink_nombre']}")
        for ex in it.get("extras", []):
            detalles.append(f"Extra: {ex['nombre']}")
        if it.get("nota_cocina"):
            for linea_n in str(it["nota_cocina"]).splitlines():
                txt_n = linea_n.strip()
                if txt_n:
                    es_parte = len(txt_n) >= 3 and txt_n[0] in ("B", "P") and txt_n[1].isdigit()
                    detalles.append(txt_n if es_parte else f"Nota: {txt_n}")

        for det in detalles:
            item_rows.append(
                f"<tr>"
                f"<td colspan='3' style='padding:0 0 2px 10px; font-size:7.5pt; color:{COLOR_BROWN_MUTED};'>• {esc(det)}</td>"
                f"</tr>"
            )

    delivery_total_row = ""
    if (pedido.get("costo_delivery") or 0) > 0:
        delivery_total_row = (
            f"<tr>"
            f"<td style='font-size:8.5pt; color:{COLOR_BROWN}; padding:1px 0;'>Delivery</td>"
            f"<td style='text-align:right; font-size:8.5pt; color:{COLOR_BROWN}; font-weight:bold; padding:1px 0;'>{format_money(pedido['costo_delivery'])}</td>"
            f"</tr>"
        )

    num_fmt = f"#{int(order_number):04d}" if str(order_number).isdigit() else f"#{esc(order_number)}"

    header_html = esc(texto_header).replace("\n", "<br>")
    pie_html = esc(texto_pie).replace("\n", "<br>")

    pie_sticker_block = ""
    if pie_icon_b64:
        pie_sticker_block = (
            f"<div style='text-align:center; margin-bottom:3px;'>"
            f"{_img_tag(pie_icon_b64, 52)}"
            f"</div>"
        )

    mp_com = pedido.get("medio_pago") or "Efectivo"
    split_com = ""
    if mp_com == "Efectivo/Transferencia":
        split_com = (
            f"<tr><td colspan='2' style='font-size:7.5pt; color:{COLOR_BROWN_MUTED}; font-weight:bold;'>"
            f"Ef.: {format_money(pedido.get('monto_efectivo', 0))} | Transf.: {format_money(pedido.get('monto_transferencia', 0))}"
            f"</td></tr>"
        )

    return f"""
<html>
<body style="font-family: 'Segoe UI', Arial, sans-serif; color:{COLOR_BROWN}; margin:0; padding:0;">
  <table width="100%" cellspacing="0" cellpadding="0"
         style="border:1.5px solid {COLOR_BROWN}; background:#FFFFFF;">
    <tr>
      <td style="background:{COLOR_ORANGE}; height:4px; font-size:1pt;">&nbsp;</td>
    </tr>
    <tr>
      <td style="padding:6px 6px 5px 6px; text-align:center;">
        {logo_block}
        <div style="font-size:13pt; font-weight:900; color:{COLOR_BROWN}; letter-spacing:1.2px;">
          {esc(nombre_local.upper())}
        </div>
        <div style="font-size:7.5pt; font-weight:bold; color:{COLOR_ORANGE}; letter-spacing:0.8px; margin-top:1px;">
          {esc(APP_SLOGAN.upper())}
        </div>
        <div style="font-size:8pt; color:{COLOR_BROWN_MUTED}; margin-top:2px;">
          {header_html}
        </div>
      </td>
    </tr>

    <tr>
      <td style="background:{COLOR_CREAM}; padding:4px 6px; text-align:center;
                 border-top:1px solid {COLOR_BROWN}; border-bottom:1px solid {COLOR_BROWN};">
        <span style="font-size:8.5pt; font-weight:900; color:{COLOR_BROWN}; letter-spacing:0.6px;">
          {cintillo_ico}TICKET CLIENTE &nbsp;•&nbsp; {num_fmt}
        </span>
      </td>
    </tr>

    <tr>
      <td style="padding:5px 6px 3px 6px;">
        <table width="100%" cellspacing="0" cellpadding="1">
          <tr>
            <td style="color:{COLOR_BROWN_MUTED}; font-size:8pt;"><b>Fecha:</b></td>
            <td style="text-align:right; color:{COLOR_BROWN}; font-size:8pt;">{esc(fecha_txt)}</td>
          </tr>
          <tr>
            <td style="color:{COLOR_BROWN_MUTED}; font-size:8pt;"><b>Cliente:</b></td>
            <td style="text-align:right; color:{COLOR_BROWN}; font-size:8pt; font-weight:bold;">{esc(pedido.get('customer_name') or 'Consumidor final')}</td>
          </tr>
          {llamador_meta}
          {delivery_meta}
          <tr>
            <td style="color:{COLOR_BROWN_MUTED}; font-size:8pt;"><b>Pago:</b></td>
            <td style="text-align:right; color:{COLOR_BROWN}; font-size:8pt;">{esc(mp_txt)}</td>
          </tr>
          {split_meta}
          {turno_meta}
        </table>
      </td>
    </tr>

    <tr>
      <td style="padding:4px 6px 5px 6px;">
        <table width="100%" cellspacing="0" cellpadding="1">
          <tr style="background:{COLOR_CREAM_LIGHT};">
            <td style="font-size:7.5pt; font-weight:bold; color:{COLOR_BROWN}; padding:3px 2px;">ÍTEM</td>
            <td style="font-size:7.5pt; font-weight:bold; color:{COLOR_BROWN}; padding:3px; text-align:center;">CANT</td>
            <td style="font-size:7.5pt; font-weight:bold; color:{COLOR_BROWN}; padding:3px 2px; text-align:right;">IMPORTE</td>
          </tr>
          {''.join(item_rows)}
        </table>
      </td>
    </tr>

    <tr>
      <td style="padding:6px; background:{COLOR_CREAM}; border-top:1.5px solid {COLOR_BROWN};">
        <table width="100%" cellspacing="0" cellpadding="1">
          <tr>
            <td style="font-size:8.5pt; color:{COLOR_BROWN}; padding:1px 0;">Subtotal</td>
            <td style="text-align:right; font-size:8.5pt; color:{COLOR_BROWN}; font-weight:bold; padding:1px 0;">{format_money(pedido.get('subtotal', 0))}</td>
          </tr>
          {delivery_total_row}
          <tr>
            <td style="font-size:11pt; font-weight:900; color:{COLOR_BROWN}; padding-top:3px; border-top:1px solid {COLOR_BROWN};">TOTAL</td>
            <td style="text-align:right; font-size:11.5pt; font-weight:900; color:{COLOR_ORANGE}; padding-top:3px; border-top:1px solid {COLOR_BROWN};">{format_money(pedido.get('total', 0))}</td>
          </tr>
        </table>
      </td>
    </tr>

    <tr>
      <td style="padding:6px; text-align:center; background:#FFFFFF;">
        {pie_sticker_block}
        <div style="font-size:8.5pt; font-weight:bold; color:{COLOR_BROWN};">{pie_html}</div>
        <div style="font-size:7.5pt; color:{COLOR_BROWN_MUTED}; margin-top:2px;">
          {esc(nombre_local)} — {esc(APP_SLOGAN)}
        </div>
        <div style="margin-top:5px; padding:3px 4px; border:1px solid {COLOR_BROWN};
                    background:{COLOR_CREAM_LIGHT}; font-size:7pt; font-weight:900;
                    color:{COLOR_BROWN}; letter-spacing:0.5px;">
          DOCUMENTO NO VÁLIDO COMO FACTURA
        </div>
      </td>
    </tr>
    <tr>
      <td style="background:{COLOR_YELLOW}; height:4px; font-size:1pt;">&nbsp;</td>
    </tr>
  </table>
</body>
</html>
"""


def construir_html_comanda_cocina(
    pedido,
    order_number,
    nombre_local=APP_NAME,
    fecha_hora=None,
    mostrar_iconos=True,
    icono_header=DEFAULT_ICON_HEADER,
    icono_item=DEFAULT_ICON_ITEM,
    icono_pie=DEFAULT_ICON_PIE,
    header_icon_width=40,
):
    """
    Genera el HTML personalizado de la Comanda de Cocina ajustado específicamente
    a una comandera térmica de 80 mm (74 mm imprimibles), con íconos GULALA y
    alto contraste legible tanto en papel térmico blanco y negro como en PDF.
    """
    fecha_txt = fecha_hora or QDateTime.currentDateTime().toString("dd/MM/yyyy hh:mm")
    esc = lambda s: html.escape(str(s or ""))
    num_fmt = f"#{int(order_number):04d}" if str(order_number).isdigit() else f"#{esc(order_number)}"

    header_icon_b64 = cargar_icono_base64(icono_header) if mostrar_iconos else ""
    item_icon_b64 = cargar_icono_base64(icono_item) if mostrar_iconos else ""
    pie_icon_b64 = cargar_icono_base64(icono_pie) if mostrar_iconos else ""
    sombrero_b64 = cargar_icono_base64("sombrero") if mostrar_iconos else ""

    es_delivery = (pedido.get("km_delivery") or 0) > 0
    if es_delivery:
        mod_bg = COLOR_ORANGE
        mod_fg = "#FFFFFF"
        mod_txt = f"DELIVERY ({pedido['km_delivery']:g} km)"
    else:
        mod_bg = COLOR_YELLOW
        mod_fg = COLOR_BROWN
        mod_txt = "MOSTRADOR / RETIRO"

    if header_icon_b64:
        header_inner = f"""
        <table width="100%" cellspacing="0" cellpadding="0">
          <tr>
            <td width="{header_icon_width + 6}" style="vertical-align:middle; text-align:center;">
              {_img_tag(header_icon_b64, header_icon_width)}
            </td>
            <td style="vertical-align:middle; text-align:left; padding-left:4px;">
              <div style="font-size:11pt; font-weight:900; color:{COLOR_BROWN}; letter-spacing:1px;">
                {esc(nombre_local.upper())}
              </div>
              <div style="font-size:8pt; font-weight:900; color:{COLOR_ORANGE}; letter-spacing:0.8px;">
                COMANDA DE COCINA
              </div>
              <div style="font-size:15pt; font-weight:900; color:{COLOR_BROWN}; margin-top:1px;">
                {num_fmt}
              </div>
            </td>
          </tr>
        </table>
        """
    else:
        header_inner = f"""
        <div style="text-align:center;">
          <div style="font-size:11pt; font-weight:900; color:{COLOR_BROWN}; letter-spacing:1px;">
            {esc(nombre_local.upper())}
          </div>
          <div style="font-size:8pt; font-weight:900; color:{COLOR_ORANGE}; letter-spacing:0.8px;">
            COMANDA DE COCINA
          </div>
          <div style="font-size:15pt; font-weight:900; color:{COLOR_BROWN}; margin-top:1px;">
            {num_fmt}
          </div>
        </div>
        """

    llamador_txt = str(pedido.get("llamador") or "").strip()
    llamador_banner = ""
    if llamador_txt:
        llamador_banner = f"""
        <tr>
          <td style="background:{COLOR_BROWN}; color:#FFFFFF; padding:5px 6px; text-align:center;
                     border-bottom:1.5px solid {COLOR_ORANGE};">
            <span style="font-size:11.5pt; font-weight:900; letter-spacing:1.2px;">
              LLAMADOR: &nbsp;N° {esc(llamador_txt)}
            </span>
          </td>
        </tr>
        """

    turno_txt = str(pedido.get("turno_nombre") or "").strip()
    turno_row = ""
    if turno_txt:
        turno_row = (
            f"<tr>"
            f"<td style='color:{COLOR_BROWN_MUTED}; font-size:7.5pt;'><b>Turno:</b></td>"
            f"<td style='text-align:right; color:{COLOR_BROWN_MUTED}; font-size:7.5pt; font-weight:bold;'>{esc(turno_txt)}</td>"
            f"</tr>"
        )

    obs_block = ""
    if pedido.get("observaciones"):
        obs_html = esc(pedido["observaciones"]).replace("\n", "<br>")
        obs_block = f"""
        <tr>
          <td style="padding:4px 6px 2px 6px;">
            <table width="100%" cellspacing="0" cellpadding="4"
                   style="background:#FEF0D1; border:1.5px solid {COLOR_BROWN};">
              <tr>
                <td style="font-size:8.5pt; color:{COLOR_BROWN};">
                  <b>OBS. PEDIDO:</b><br>{obs_html}
                </td>
              </tr>
            </table>
          </td>
        </tr>
        """

    items_html = []
    for it in pedido.get("items", []):
        nombre = it.get("nombre", "")
        proteina = it.get("opcion_proteina") or ""
        qty = it.get("qty", 1)

        prot_badge = ""
        if proteina:
            prot_badge = (
                f"&nbsp;<span style='background:{COLOR_BROWN}; color:#FFFFFF; "
                f"font-size:7.5pt; font-weight:bold; padding:1px 4px;'>"
                f"&nbsp;{esc(proteina.upper())}&nbsp;</span>"
            )

        ico_cell = (
            f"<td width='22' style='vertical-align:top; padding-top:2px;'>"
            f"{_img_tag(item_icon_b64, 18)}</td>"
            if item_icon_b64
            else ""
        )

        mod_lines = []
        if it.get("excluded_ingredient_names"):
            mod_lines.append(
                f"<div style='background:{COLOR_PELIGRO_SOFT}; color:{COLOR_PELIGRO}; "
                f"border:1px solid {COLOR_PELIGRO}; font-size:8.5pt; font-weight:bold; "
                f"padding:2px 4px; margin-top:2px;'>"
                f"SIN: {esc(', '.join(it['excluded_ingredient_names']))}</div>"
            )
        if it.get("added_ingredient_names"):
            mod_lines.append(
                f"<div style='background:{COLOR_CREAM}; color:{COLOR_BROWN}; "
                f"border:1px solid {COLOR_BROWN}; font-size:8.5pt; font-weight:bold; "
                f"padding:2px 4px; margin-top:2px;'>"
                f"+ AGREGAR: {esc(', '.join(it['added_ingredient_names']))}</div>"
            )
        if it.get("side_nombre"):
            mod_lines.append(
                f"<div style='font-size:8.5pt; color:{COLOR_BROWN}; margin-top:2px;'>"
                f"<b>Acomp.:</b> {esc(it['side_nombre'])}</div>"
            )
        if it.get("drink_nombre"):
            mod_lines.append(
                f"<div style='font-size:8.5pt; color:{COLOR_BROWN}; margin-top:2px;'>"
                f"<b>Bebida:</b> {esc(it['drink_nombre'])}</div>"
            )
        for ex in it.get("extras", []):
            mod_lines.append(
                f"<div style='font-size:8.5pt; color:{COLOR_ORANGE}; font-weight:bold; margin-top:2px;'>"
                f"★ EXTRA: {esc(ex['nombre'])}</div>"
            )
        if it.get("nota_cocina"):
            nota_str = str(it["nota_cocina"]).strip()
            nota_html = esc(nota_str).replace("\n", "<br>")
            es_parte = len(nota_str) >= 3 and nota_str[0] in ("B", "P") and nota_str[1].isdigit()
            pref = "" if es_parte else "NOTA: "
            mod_lines.append(
                f"<div style='background:#FEF0D1; color:{COLOR_BROWN}; "
                f"border:1px solid {COLOR_ORANGE}; font-size:8.5pt; font-weight:bold; "
                f"padding:2px 4px; margin-top:2px;'>"
                f"{pref}{nota_html}</div>"
            )

        items_html.append(f"""
        <tr>
          <td style="padding:5px 0; border-bottom:1px dashed {COLOR_BROWN};">
            <table width="100%" cellspacing="0" cellpadding="0">
              <tr>
                {ico_cell}
                <td style="vertical-align:top;">
                  <div style="font-size:10pt; font-weight:900; color:{COLOR_BROWN};">
                    <span style="color:{COLOR_ORANGE};">{qty}x</span> {esc(nombre)}{prot_badge}
                  </div>
                  {''.join(mod_lines)}
                </td>
              </tr>
            </table>
          </td>
        </tr>
        """)

    cintillo_ico = f"{_img_tag(sombrero_b64, 16, 'vertical-align:middle;')}&nbsp;" if sombrero_b64 else ""

    pie_block = ""
    if pie_icon_b64:
        pie_block = f"""
        <tr>
          <td style="padding:6px 6px 4px 6px; text-align:center; background:#FFFFFF;">
            {_img_tag(pie_icon_b64, 50)}
          </td>
        </tr>
        """

    mp_com = pedido.get("medio_pago") or "Efectivo"
    split_com = ""
    if mp_com == "Efectivo/Transferencia":
        split_com = (
            f"<tr><td colspan='2' style='font-size:7.5pt; color:{COLOR_BROWN_MUTED}; font-weight:bold;'>"
            f"Ef.: {format_money(pedido.get('monto_efectivo', 0))} | Transf.: {format_money(pedido.get('monto_transferencia', 0))}"
            f"</td></tr>"
        )

    return f"""
<html>
<body style="font-family: 'Segoe UI', Arial, sans-serif; color:{COLOR_BROWN}; margin:0; padding:0;">
  <table width="100%" cellspacing="0" cellpadding="0"
         style="border:1.5px solid {COLOR_BROWN}; background:#FFFFFF;">
    <tr>
      <td style="background:{COLOR_BROWN}; height:5px; font-size:1pt;">&nbsp;</td>
    </tr>

    <tr>
      <td style="padding:6px; background:{COLOR_CREAM_LIGHT};
                 border-bottom:1.5px solid {COLOR_BROWN};">
        {header_inner}
      </td>
    </tr>

    <tr>
      <td style="background:{mod_bg}; color:{mod_fg}; padding:4px 6px; text-align:center;
                 font-size:9.5pt; font-weight:900; letter-spacing:0.8px;
                 border-bottom:1px solid {COLOR_BROWN};">
        {esc(mod_txt)}
      </td>
    </tr>

    {llamador_banner}

    <tr>
      <td style="padding:4px 6px 3px 6px; border-bottom:1px solid {COLOR_BORDER_STRONG};">
        <table width="100%" cellspacing="0" cellpadding="1">
          <tr>
            <td style="color:{COLOR_BROWN_MUTED}; font-size:8pt;"><b>Fecha:</b></td>
            <td style="text-align:right; color:{COLOR_BROWN}; font-size:8pt; font-weight:bold;">{esc(fecha_txt)}</td>
          </tr>
          <tr>
            <td style="color:{COLOR_BROWN_MUTED}; font-size:8pt;"><b>Cliente:</b></td>
            <td style="text-align:right; color:{COLOR_BROWN}; font-size:9pt; font-weight:900;">{esc(pedido.get('customer_name') or 'Consumidor final')}</td>
          </tr>
          {turno_row}
        </table>
      </td>
    </tr>

    {obs_block}

    <tr>
      <td style="background:{COLOR_CREAM}; padding:4px 6px; text-align:center;
                 border-top:1px solid {COLOR_BROWN}; border-bottom:1px solid {COLOR_BROWN};">
        <span style="font-size:8.5pt; font-weight:900; color:{COLOR_BROWN}; letter-spacing:0.6px;">
          {cintillo_ico}DETALLE DE PREPARACIÓN
        </span>
      </td>
    </tr>

    <tr>
      <td style="padding:2px 6px 5px 6px;">
        <table width="100%" cellspacing="0" cellpadding="0">
          {''.join(items_html)}
        </table>
      </td>
    </tr>

    <tr>
      <td style="padding:5px 6px; background:{COLOR_CREAM}; border-top:1.5px solid {COLOR_BROWN};">
        <table width="100%" cellspacing="0" cellpadding="1">
          <tr>
            <td style="font-size:8.5pt; font-weight:bold; color:{COLOR_BROWN};">
              Pago: {esc(mp_com)}
            </td>
            <td style="text-align:right; font-size:10pt; font-weight:900; color:{COLOR_ORANGE};">
              TOTAL: {format_money(pedido.get('total', 0))}
            </td>
          </tr>
          {split_com}
        </table>
      </td>
    </tr>

    {pie_block}

    <tr>
      <td style="background:{COLOR_ORANGE}; height:4px; font-size:1pt;">&nbsp;</td>
    </tr>
  </table>
</body>
</html>
"""


def construir_html_cierre_caja(
    datos_cierre: dict,
    nombre_local=APP_NAME,
    logo_b64="",
    fecha_hora=None,
    mostrar_iconos=True,
    icono_header=DEFAULT_ICON_HEADER,
    logo_width=54,
):
    """
    Genera el HTML resumido del Ticket «CIERRE DE CAJA» en formato comandera de 80 mm:
    muestra turno, resumen de productos vendidos, separación exacta entre Efectivo,
    Transferencia (incluyendo la parte de pagos mixtos) y Tarjeta, más la sumatoria total.
    """
    fecha_txt = fecha_hora or QDateTime.currentDateTime().toString("dd/MM/yyyy hh:mm")
    esc = lambda s: html.escape(str(s or ""))

    sombrero_b64 = cargar_icono_base64("sombrero") if mostrar_iconos else ""
    hdr_ico_b64 = logo_b64 or (cargar_icono_base64(icono_header) if mostrar_iconos else "")
    cintillo_ico = f"{_img_tag(sombrero_b64, 15, 'vertical-align:middle;')}&nbsp;" if sombrero_b64 else ""

    logo_block = ""
    if hdr_ico_b64:
        logo_block = (
            f"<div style='text-align:center; margin-bottom:3px;'>"
            f"{_img_tag(hdr_ico_b64, logo_width)}"
            f"</div>"
        )

    prod_rows = []
    productos = datos_cierre.get("productos") or []
    for p in productos:
        prod_rows.append(
            f"<tr>"
            f"<td style='padding:2px 2px 2px 0; font-size:8pt; color:{COLOR_BROWN}; border-top:1px solid {COLOR_CREAM};'>{esc(p['nombre'])}</td>"
            f"<td style='padding:2px 3px; text-align:center; font-size:8pt; font-weight:bold; color:{COLOR_BROWN}; border-top:1px solid {COLOR_CREAM};'>x{int(p['unidades'] or 0)}</td>"
            f"<td style='padding:2px 0 2px 3px; text-align:right; font-size:8pt; font-weight:bold; color:{COLOR_BROWN}; border-top:1px solid {COLOR_CREAM};'>{format_money(p['total_monto'] or 0)}</td>"
            f"</tr>"
        )
    if not prod_rows:
        prod_rows.append(
            f"<tr><td colspan='3' style='padding:5px; text-align:center; font-size:8pt; color:{COLOR_BROWN_MUTED};'>Sin ventas registradas en este turno</td></tr>"
        )

    tarjeta_row = ""
    if (datos_cierre.get("total_tarjeta") or 0) > 0:
        tarjeta_row = (
            f"<tr>"
            f"<td style='font-size:8.5pt; color:{COLOR_BROWN}; padding:2px 0;'><b>Tarjeta:</b></td>"
            f"<td style='text-align:right; font-size:8.5pt; font-weight:bold; color:{COLOR_BROWN}; padding:2px 0;'>{format_money(datos_cierre['total_tarjeta'])}</td>"
            f"</tr>"
        )

    mixtas_nota = ""
    if (datos_cierre.get("cant_mixtas") or 0) > 0:
        mixtas_nota = (
            f"<tr>"
            f"<td colspan='2' style='font-size:7pt; color:{COLOR_BROWN_MUTED}; padding-top:1px;'>"
            f"* Incluye {datos_cierre['cant_mixtas']} venta(s) mixta(s) Ef./Transf. ya repartidas arriba."
            f"</td>"
            f"</tr>"
        )

    return f"""
<html>
<body style="font-family: 'Segoe UI', Arial, sans-serif; color:{COLOR_BROWN}; margin:0; padding:0;">
  <table width="100%" cellspacing="0" cellpadding="0"
         style="border:1.5px solid {COLOR_BROWN}; background:#FFFFFF;">
    <tr>
      <td style="background:{COLOR_BROWN}; height:5px; font-size:1pt;">&nbsp;</td>
    </tr>
    <tr>
      <td style="padding:6px; text-align:center; background:{COLOR_CREAM_LIGHT};">
        {logo_block}
        <div style="font-size:12.5pt; font-weight:900; color:{COLOR_BROWN}; letter-spacing:1.2px;">
          {esc(nombre_local.upper())}
        </div>
        <div style="font-size:7.5pt; font-weight:bold; color:{COLOR_ORANGE};">
          RESUMEN DE TURNO
        </div>
      </td>
    </tr>

    <tr>
      <td style="background:{COLOR_BROWN}; color:#FFFFFF; padding:5px 6px; text-align:center;
                 border-top:1.5px solid {COLOR_ORANGE}; border-bottom:1.5px solid {COLOR_ORANGE};">
        <span style="font-size:10.5pt; font-weight:900; letter-spacing:1.2px;">
          CIERRE DE CAJA
        </span>
      </td>
    </tr>

    <tr>
      <td style="padding:5px 6px; border-bottom:1px solid {COLOR_BORDER_STRONG};">
        <table width="100%" cellspacing="0" cellpadding="1">
          <tr>
            <td style="font-size:8pt; color:{COLOR_BROWN_MUTED};"><b>Turno:</b></td>
            <td style="text-align:right; font-size:8pt; font-weight:bold; color:{COLOR_BROWN};">{esc(datos_cierre.get('turno_nombre') or 'Turno')}</td>
          </tr>
          <tr>
            <td style="font-size:8pt; color:{COLOR_BROWN_MUTED};"><b>Horario:</b></td>
            <td style="text-align:right; font-size:8pt; color:{COLOR_BROWN};">{esc(datos_cierre.get('turno_horario') or '—')}</td>
          </tr>
          <tr>
            <td style="font-size:8pt; color:{COLOR_BROWN_MUTED};"><b>Emitido:</b></td>
            <td style="text-align:right; font-size:8pt; color:{COLOR_BROWN};">{esc(fecha_txt)}</td>
          </tr>
          <tr>
            <td style="font-size:8pt; color:{COLOR_BROWN_MUTED};"><b>Comandas / Uds.:</b></td>
            <td style="text-align:right; font-size:8pt; font-weight:bold; color:{COLOR_BROWN};">
              {int(datos_cierre.get('cantidad_ordenes') or 0)} ventas ({int(datos_cierre.get('unidades_totales') or 0)} uds.)
            </td>
          </tr>
        </table>
      </td>
    </tr>

    <tr>
      <td style="background:{COLOR_CREAM}; padding:4px 6px; text-align:center;
                 border-bottom:1px solid {COLOR_BROWN};">
        <span style="font-size:8pt; font-weight:900; color:{COLOR_BROWN}; letter-spacing:0.6px;">
          {cintillo_ico}RESUMEN DE LO VENDIDO
        </span>
      </td>
    </tr>

    <tr>
      <td style="padding:4px 6px 5px 6px;">
        <table width="100%" cellspacing="0" cellpadding="1">
          <tr style="background:{COLOR_CREAM_LIGHT};">
            <td style="font-size:7.5pt; font-weight:bold; color:{COLOR_BROWN}; padding:2px;">PRODUCTO</td>
            <td style="font-size:7.5pt; font-weight:bold; color:{COLOR_BROWN}; padding:2px; text-align:center;">CANT</td>
            <td style="font-size:7.5pt; font-weight:bold; color:{COLOR_BROWN}; padding:2px; text-align:right;">IMPORTE</td>
          </tr>
          {''.join(prod_rows)}
        </table>
      </td>
    </tr>

    <tr>
      <td style="background:{COLOR_CREAM}; padding:4px 6px; text-align:center;
                 border-top:1px solid {COLOR_BROWN}; border-bottom:1px solid {COLOR_BROWN};">
        <span style="font-size:8pt; font-weight:900; color:{COLOR_BROWN}; letter-spacing:0.6px;">
          DESGLOSE POR MEDIO DE PAGO
        </span>
      </td>
    </tr>

    <tr>
      <td style="padding:6px; background:#FFFFFF;">
        <table width="100%" cellspacing="0" cellpadding="2">
          <tr>
            <td style="font-size:9pt; color:{COLOR_BROWN};"><b>EFECTIVO:</b></td>
            <td style="text-align:right; font-size:9.5pt; font-weight:900; color:{COLOR_BROWN};">{format_money(datos_cierre.get('total_efectivo') or 0)}</td>
          </tr>
          <tr>
            <td style="font-size:9pt; color:{COLOR_BROWN};"><b>TRANSFERENCIA:</b></td>
            <td style="text-align:right; font-size:9.5pt; font-weight:900; color:{COLOR_BROWN};">{format_money(datos_cierre.get('total_transferencia') or 0)}</td>
          </tr>
          {tarjeta_row}
          <tr>
            <td style="font-size:8pt; color:{COLOR_BROWN_MUTED}; border-top:1px dashed {COLOR_BORDER_STRONG}; padding-top:3px;">Delivery cobrado:</td>
            <td style="text-align:right; font-size:8pt; font-weight:bold; color:{COLOR_BROWN_MUTED}; border-top:1px dashed {COLOR_BORDER_STRONG}; padding-top:3px;">{format_money(datos_cierre.get('total_delivery') or 0)}</td>
          </tr>
          {mixtas_nota}
        </table>
      </td>
    </tr>

    <tr>
      <td style="padding:7px 6px; background:{COLOR_CREAM}; border-top:2px solid {COLOR_BROWN};">
        <table width="100%" cellspacing="0" cellpadding="1">
          <tr>
            <td style="font-size:10.5pt; font-weight:900; color:{COLOR_BROWN};">TOTAL CAJA</td>
            <td style="text-align:right; font-size:12pt; font-weight:900; color:{COLOR_ORANGE};">{format_money(datos_cierre.get('total_general') or 0)}</td>
          </tr>
        </table>
      </td>
    </tr>

    <tr>
      <td style="padding:5px 6px; text-align:center; background:#FFFFFF;">
        <div style="font-size:7pt; font-weight:bold; color:{COLOR_BROWN_MUTED};">
          COMPROBANTE INTERNO DE CIERRE DE CAJA — {esc(nombre_local)}
        </div>
      </td>
    </tr>
    <tr>
      <td style="background:{COLOR_ORANGE}; height:4px; font-size:1pt;">&nbsp;</td>
    </tr>
  </table>
</body>
</html>
"""


def _preparar_documento_80mm(contenido: str, es_html: bool = True):
    """
    Maqueta el QTextDocument al ancho exacto de un rollo térmico de 80 mm
    (74 mm imprimibles) y devuelve (doc, doc_width_px, alto_pagina_mm).
    """
    screen = QGuiApplication.primaryScreen()
    screen_dpi = float(screen.logicalDotsPerInchX()) if screen else 96.0
    if screen_dpi <= 0:
        screen_dpi = 96.0

    doc_width_px = (ROLLO_IMPRIMIBLE_MM / 25.4) * screen_dpi

    doc = QTextDocument()
    doc.setDocumentMargin(0)
    if es_html:
        doc.setHtml(contenido)
    else:
        doc.setPlainText(contenido)
    doc.setTextWidth(doc_width_px)

    content_height_px = doc.size().height()
    content_height_mm = (content_height_px * 25.4) / screen_dpi
    alto_pagina_mm = max(60.0, content_height_mm + (ROLLO_MARGEN_Y_MM * 2) + 4.0)
    return doc, doc_width_px, alto_pagina_mm


def configurar_impresora_80mm(printer: QPrinter, alto_pagina_mm: float):
    """Configura la QPrinter con papel personalizado de rollo térmico 80 mm x alto dinámico."""
    page_size = QPageSize(
        QSizeF(ROLLO_ANCHO_MM, alto_pagina_mm),
        QPageSize.Unit.Millimeter,
        "Comandera 80mm",
        QPageSize.SizeMatchPolicy.ExactMatch,
    )
    layout = QPageLayout(
        page_size,
        QPageLayout.Orientation.Portrait,
        QMarginsF(ROLLO_MARGEN_X_MM, ROLLO_MARGEN_Y_MM, ROLLO_MARGEN_X_MM, ROLLO_MARGEN_Y_MM),
        QPageLayout.Unit.Millimeter,
    )
    printer.setPageLayout(layout)
    printer.setFullPage(False)


def imprimir_documento_80mm(printer: QPrinter, doc: QTextDocument, doc_width_px: float):
    """
    Dibuja el documento escalado con precisión al ancho imprimible de 80 mm,
    evitando numeración de página y desbordes en impresoras térmicas y PDF.
    """
    painter = QPainter()
    if not painter.begin(printer):
        return False
    try:
        dpi_x = float(printer.logicalDpiX()) or 96.0
        target_width_px = (ROLLO_IMPRIMIBLE_MM / 25.4) * dpi_x
        paint_rect = printer.pageRect(QPrinter.Unit.DevicePixel)
        effective_width_px = min(float(paint_rect.width()), target_width_px)
        scale = effective_width_px / doc_width_px if doc_width_px > 0 else 1.0
        painter.save()
        painter.scale(scale, scale)
        doc.drawContents(painter)
        painter.restore()
    finally:
        painter.end()
    return True


class TicketPrinter:
    """Genera y envía a imprimir ambos tickets en formato comandera térmica de 80 mm."""

    def __init__(self, parent_widget):
        self.parent = parent_widget
        self.config = self._cargar_config()

    # ------------------------------------------------------------------
    def _cargar_config(self):
        conn = get_connection()
        cur = conn.cursor()
        cfg = {}
        for key in (
            "nombre_local", "texto_ticket_header", "texto_ticket_pie",
            "impresora_ticket", "impresora_comanda", "logo_bytes",
            "mostrar_iconos_comanda", "icono_comanda_header",
            "icono_comanda_item", "icono_ticket_pie",
        ):
            row = cur.execute("SELECT value FROM settings WHERE key=?", (key,)).fetchone()
            cfg[key] = row["value"] if row else None
        conn.close()
        return cfg

    def _nombre_local(self):
        return self.config.get("nombre_local") or APP_NAME

    def _texto_header(self):
        return self.config.get("texto_ticket_header") or "GULALA - Burritos y Combos"

    def _texto_pie(self):
        return self.config.get("texto_ticket_pie") or "¡Gracias por tu compra!"

    def _mostrar_iconos(self) -> bool:
        val = self.config.get("mostrar_iconos_comanda")
        if val is None:
            return True
        return str(val).strip().lower() not in ("0", "false", "no")

    def _icono_header(self) -> str:
        val = self.config.get("icono_comanda_header")
        return DEFAULT_ICON_HEADER if val is None else val

    def _icono_item(self) -> str:
        val = self.config.get("icono_comanda_item")
        return DEFAULT_ICON_ITEM if val is None else val

    def _icono_pie(self) -> str:
        val = self.config.get("icono_ticket_pie")
        return DEFAULT_ICON_PIE if val is None else val

    # ------------------------------------------------------------------
    def imprimir_doble(self, pedido, order_number):
        ok_cliente = self._imprimir_con_impresora(
            self._html_ticket_cliente(pedido, order_number),
            self.config.get("impresora_ticket") or "",
            "Ticket Cliente",
            es_html=True,
        )
        ok_cocina = self._imprimir_con_impresora(
            self._html_comanda_cocina(pedido, order_number),
            self.config.get("impresora_comanda") or "",
            "Comanda Cocina",
            es_html=True,
        )
        return ok_cliente and ok_cocina

    # ------------------------------------------------------------------
    def _imprimir_con_impresora(self, contenido, nombre_impresora, tipo, es_html=True):
        doc, doc_width_px, alto_pagina_mm = _preparar_documento_80mm(contenido, es_html=es_html)

        printer = QPrinter(QPrinter.PrinterMode.HighResolution)
        if nombre_impresora:
            printer.setPrinterName(nombre_impresora)
        configurar_impresora_80mm(printer, alto_pagina_mm)

        dialog = QPrintDialog(printer, self.parent)
        if dialog.exec() != dialog.DialogCode.Accepted:
            nombre_archivo = (
                f"respaldo_{tipo.replace(' ', '_')}_"
                f"{QDateTime.currentDateTime().toString('yyyyMMdd_hhmmss')}.pdf"
            )
            os.makedirs(PDF_BACKUP_DIR, exist_ok=True)
            ruta = os.path.join(PDF_BACKUP_DIR, nombre_archivo)
            printer.setOutputFileName(ruta)
            printer.setOutputFormat(QPrinter.OutputFormat.PdfFormat)

        # Reafirmar formato 80 mm tras el diálogo para evitar que Windows vuelva a A4
        configurar_impresora_80mm(printer, alto_pagina_mm)
        return imprimir_documento_80mm(printer, doc, doc_width_px)

    # ------------------------------------------------------------------
    def _html_ticket_cliente(self, pedido, order_number):
        logo_b64 = cargar_logo_base64(self.config.get("logo_bytes"))
        return construir_html_ticket_cliente(
            pedido=pedido,
            order_number=order_number,
            nombre_local=self._nombre_local(),
            texto_header=self._texto_header(),
            texto_pie=self._texto_pie(),
            logo_b64=logo_b64,
            mostrar_iconos=self._mostrar_iconos(),
            icono_item=self._icono_item(),
            icono_pie=self._icono_pie(),
        )

    # ------------------------------------------------------------------
    def _html_comanda_cocina(self, pedido, order_number):
        return construir_html_comanda_cocina(
            pedido=pedido,
            order_number=order_number,
            nombre_local=self._nombre_local(),
            mostrar_iconos=self._mostrar_iconos(),
            icono_header=self._icono_header(),
            icono_item=self._icono_item(),
            icono_pie=self._icono_pie(),
        )

    def html_cierre_caja(self, datos_cierre: dict) -> str:
        logo_b64 = cargar_logo_base64(self.config.get("logo_bytes"))
        return construir_html_cierre_caja(
            datos_cierre=datos_cierre,
            nombre_local=self._nombre_local(),
            logo_b64=logo_b64,
            mostrar_iconos=self._mostrar_iconos(),
            icono_header=self._icono_header(),
        )

    def imprimir_cierre_caja(self, datos_cierre: dict):
        return self._imprimir_con_impresora(
            self.html_cierre_caja(datos_cierre),
            self.config.get("impresora_ticket") or "",
            "Cierre de Caja",
            es_html=True,
        )

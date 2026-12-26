"""Perfiles de empresas ficticias. Agregar una industria = agregar un perfil; el generador no cambia."""
from dataclasses import dataclass, field


@dataclass
class P:
    sku: str
    name: str
    cat: str
    price: float
    cost: float
    base: float                 # unidades/día en una sucursal de escala 1
    elasticity: float = -1.0
    shelf: int | None = None    # días de vida útil; None = no perecedero
    supplier: str = "GEN"
    growth: float = 0.0         # tendencia anual propia
    season: tuple[int, int] | None = None  # (MMDD inicio, MMDD fin)


@dataclass
class B:
    code: str
    name: str
    region: str
    profile: str
    scale: float
    growth: float
    dow: list[float]
    hours: dict[int, float]     # perfil horario relativo
    holiday: float
    noise: float
    affinity: dict[str, float] = field(default_factory=dict)
    rain: float = 0.0
    travel: float = 0.0         # sensibilidad a temporadas de viaje
    closes_holidays: bool = True
    shift: tuple[float, float] | None = None  # (fracción de la historia, multiplicador): cambio de comportamiento


@dataclass
class CompanyProfile:
    code: str
    name: str
    industry: str
    categories: dict[str, dict]
    suppliers: dict[str, tuple[str, int]]
    regions: dict[str, str]
    branches: list[B]
    products: list[P]
    promo_pct: list[int]
    with_tickets: bool = True


def _hours(peaks, lo, hi):
    return {h: 0.25 + sum(w * 2.718 ** (-((h - c) ** 2) / (2 * s * s)) for c, s, w in peaks) for h in range(lo, hi)}


CAFE = CompanyProfile(
    code="CAFE-DEMO", name="Cadena Cafeterías Demo (sintética)", industry="Cafeterías",
    # temp: efecto por cada 10 °C sobre la media; amp/phase: estacionalidad anual (fase = día del pico)
    categories={
        "HOT": dict(name="Bebidas calientes", target=28, temp=-0.16, amp=0.10, phase=10),
        "COLD": dict(name="Bebidas frías", target=30, temp=0.20, amp=0.10, phase=140),
        "FRAP": dict(name="Frappés", target=32, temp=0.24, amp=0.12, phase=140),
        "BAKE": dict(name="Panadería", target=38, temp=-0.04, amp=0.05, phase=350),
        "DONUT": dict(name="Donas", target=36, temp=0.0, amp=0.04, phase=340),
        "FOOD": dict(name="Alimentos", target=42, temp=0.0, amp=0.03, phase=200),
        "MERCH": dict(name="Merchandise", target=50, temp=0.0, amp=0.30, phase=350),
        "SEAS": dict(name="Productos de temporada", target=34, temp=0.0, amp=0.0, phase=0),
    },
    suppliers={"TOST": ("Tostadora Ficticia del Valle", 5), "PAN": ("Panificadora Ejemplo", 1),
               "LAC": ("Lácteos Muestra", 2), "GEN": ("Distribuidora General Demo", 7)},
    regions={"METRO": "Metropolitana", "SUR": "Sur"},
    branches=[
        B("CENTRO", "Sucursal Centro", "METRO", "Alto tráfico peatonal", 1.45, 0.06,
          [0.95, 0.97, 1.00, 1.03, 1.15, 1.10, 0.80], _hours([(9, 1.3, 1.6), (13.5, 1.4, 1.0), (18, 1.6, 1.2)], 7, 22),
          1.15, 0.05, {"DONUT": 1.15}, rain=-0.10),
        B("NORTE", "Sucursal Norte", "METRO", "Clientes residenciales y oficinas", 1.10, 0.10,
          [1.12, 1.15, 1.15, 1.10, 1.05, 0.78, 0.65], _hours([(8.5, 1.1, 2.2), (15, 1.6, 0.8)], 7, 21),
          0.75, 0.05, {"HOT": 1.15, "FOOD": 1.2, "MERCH": 0.7}, rain=-0.03),
        B("SUR", "Sucursal Sur", "SUR", "Demanda variable y menor volumen", 0.62, 0.02,
          [0.85, 0.88, 0.92, 0.98, 1.15, 1.25, 0.97], _hours([(10, 1.8, 1.0), (18.5, 1.8, 1.3)], 8, 21),
          1.05, 0.11, {"FRAP": 1.2, "BAKE": 0.85}, rain=-0.08, shift=(0.62, 0.88)),
        B("AEROP", "Sucursal Aeropuerto", "METRO", "Horarios y temporadas de viaje", 1.25, 0.08,
          [1.08, 0.92, 0.92, 1.02, 1.18, 0.88, 1.00], _hours([(6.5, 1.4, 2.0), (12, 2.0, 0.8), (19, 2.0, 1.0)], 5, 23),
          1.20, 0.06, {"FOOD": 1.35, "MERCH": 1.8}, travel=0.28, closes_holidays=False),
    ],
    products=[
        P("HOT-01", "Café americano", "HOT", 42, 9.5, 19, -0.7, None, "TOST"),
        P("HOT-02", "Latte", "HOT", 58, 15.5, 16, -0.9, None, "TOST", 0.03),
        P("HOT-03", "Capuchino", "HOT", 56, 15, 13, -0.9, None, "TOST"),
        P("HOT-04", "Mocha", "HOT", 64, 19, 7, -1.1, None, "TOST"),
        P("HOT-05", "Té chai latte", "HOT", 62, 17, 4.5, -1.1, None, "TOST", 0.12),
        P("HOT-06", "Chocolate caliente", "HOT", 55, 16, 5, -1.0, None, "GEN"),
        P("COL-01", "Café helado", "COLD", 52, 13, 9, -1.0, None, "TOST"),
        P("COL-02", "Cold brew", "COLD", 62, 15, 6, -1.0, None, "TOST", 0.18),
        P("COL-03", "Té helado de limón", "COLD", 45, 10, 6, -1.0, None, "GEN"),
        P("COL-04", "Agua embotellada", "COLD", 25, 8.5, 11, -0.6, None, "GEN"),
        P("COL-05", "Jugo de naranja", "COLD", 48, 18, 5, -1.0, 3, "LAC", -0.06),
        P("FRA-01", "Frappé moka", "FRAP", 74, 22, 8, -1.2, None, "TOST"),
        P("FRA-02", "Frappé caramelo", "FRAP", 76, 23, 7.5, -1.2, None, "TOST"),
        P("FRA-03", "Frappé cookies & cream", "FRAP", 79, 25, 5.5, -1.3, None, "GEN", 0.05),
        P("FRA-04", "Frappé matcha", "FRAP", 82, 27, 3, -1.3, None, "GEN", 0.20),
        P("BAK-01", "Croissant de mantequilla", "BAKE", 38, 13.5, 12, -0.9, 2, "PAN"),
        P("BAK-02", "Muffin de arándano", "BAKE", 42, 15, 7, -1.0, 3, "PAN"),
        P("BAK-03", "Panqué de plátano", "BAKE", 40, 13, 5, -1.0, 4, "PAN"),
        P("BAK-04", "Rol de canela", "BAKE", 45, 15.5, 6, -1.1, 2, "PAN"),
        P("BAK-05", "Galleta con chispas", "BAKE", 30, 9, 10, -1.0, 5, "PAN"),
        P("DON-01", "Dona glaseada", "DONUT", 26, 8, 13, -1.1, 2, "PAN"),
        P("DON-02", "Dona de chocolate", "DONUT", 29, 9.5, 11, -1.1, 2, "PAN"),
        P("DON-03", "Dona rellena", "DONUT", 34, 12.5, 5, -1.2, 2, "PAN", -0.12),
        P("FOO-01", "Panini de pavo", "FOOD", 92, 38, 6, -1.0, 3, "PAN"),
        P("FOO-02", "Bagel con queso crema", "FOOD", 68, 25, 5, -1.0, 3, "PAN"),
        P("FOO-03", "Ensalada César", "FOOD", 98, 43, 2.8, -1.1, 2, "LAC"),
        P("MER-01", "Taza cerámica", "MERCH", 189, 82, 0.35, -1.4, None, "GEN"),
        P("MER-02", "Termo de acero", "MERCH", 349, 165, 0.22, -1.5, None, "GEN"),
        P("SEA-01", "Latte de calabaza", "SEAS", 72, 21, 9, -1.0, None, "TOST", 0.04, (915, 1130)),
        P("SEA-02", "Ponche navideño", "SEAS", 66, 20, 9, -1.0, None, "GEN", 0.02, (1120, 110)),
    ],
    promo_pct=[10, 15, 20, 25],
)

# Segunda empresa de otra industria: demuestra el modelo multiempresa y sirve para probar el aislamiento.
MODA = CompanyProfile(
    code="MODA-DEMO", name="Tiendas de Ropa Demo (sintética)", industry="Tiendas de ropa",
    categories={"TOP": dict(name="Playeras y camisas", target=45, temp=0.10, amp=0.08, phase=150),
                "BOT": dict(name="Pantalones", target=48, temp=0.0, amp=0.05, phase=330),
                "OUT": dict(name="Abrigos", target=50, temp=-0.35, amp=0.35, phase=350)},
    suppliers={"TEX": ("Textiles Muestra", 14)},
    regions={"NAC": "Nacional"},
    branches=[
        B("PLAZA", "Tienda Plaza", "NAC", "Centro comercial", 1.2, 0.05, [0.75, 0.75, 0.8, 0.9, 1.15, 1.45, 1.2],
          _hours([(18, 2.5, 1.5)], 11, 21), 1.3, 0.08),
        B("OUTLET", "Tienda Outlet", "NAC", "Precio bajo, fin de semana", 0.8, 0.03, [0.6, 0.6, 0.7, 0.85, 1.1, 1.7, 1.45],
          _hours([(16, 2.5, 1.5)], 10, 20), 1.4, 0.10)],
    products=[P("TOP-01", "Playera básica", "TOP", 199, 80, 7, -1.4, None, "TEX"),
              P("TOP-02", "Camisa casual", "TOP", 449, 190, 3, -1.4, None, "TEX"),
              P("TOP-03", "Blusa estampada", "TOP", 379, 160, 3, -1.4, None, "TEX", 0.05),
              P("BOT-01", "Pantalón mezclilla", "BOT", 599, 270, 3, -1.3, None, "TEX"),
              P("BOT-02", "Pantalón vestir", "BOT", 649, 300, 1.4, -1.3, None, "TEX", -0.05),
              P("BOT-03", "Shorts", "BOT", 329, 140, 2, -1.4, None, "TEX", 0.0, (315, 930)),
              P("OUT-01", "Chamarra ligera", "OUT", 899, 430, 1.2, -1.5, None, "TEX"),
              P("OUT-02", "Abrigo invierno", "OUT", 1499, 720, 1.0, -1.5, None, "TEX", 0.0, (1015, 228))],
    promo_pct=[20, 30, 40],
)

PROFILES = {p.code: p for p in (CAFE, MODA)}

# Inversiones — Portfolio Tracker + Analizador de Acciones

Aplicación web en Python (Flask) para:

- Registrar compras y ventas de acciones
- Ver tu portafolio con precios actualizados
- Analizar empresas con métricas fundamentales, técnicas y de crecimiento
- Evaluar acciones contra 5 estrategias de inversión predefinidas
- Ejecutar un screener múltiple para comparar varias acciones a la vez
- Mantener una watchlist de empresas a seguir

## Fuente de datos

Esta versión usa **Financial Modeling Prep (FMP)** como única fuente de datos. FMP es una API profesional que ofrece:

- Perfil de la empresa (sector, industria, país, descripción)
- Precio actual y market cap
- Ratios fundamentales (P/E, P/B, ROE, ROA, márgenes, deuda…)
- Crecimiento de ingresos y beneficios
- Histórico de precios (para análisis técnico)

El plan **gratuito de FMP da 250 llamadas/día**, suficiente para uso personal. Si analizas mucho, hay planes de pago muy asequibles.

## Requisitos

- Python 3.10+
- Conexión a internet
- API key gratuita de Financial Modeling Prep

## Instalación

### 1. Obtener una API key gratuita de FMP

1. Ve a https://site.financialmodelingprep.com/developer/docs
2. Regístrate (solo email + contraseña)
3. Una vez dentro, copia tu API key del dashboard

### 2. Instalar la app

```bash
git clone https://github.com/TU_USUARIO/Inversiones.git
cd Inversiones
python3 -m venv venv
source venv/bin/activate          # En Windows: venv\Scripts\activate
pip install -r requirements.txt
```

### 3. Configurar tu API key

Copia la plantilla y pega tu key:

```bash
cp config.example.py config.py
```

Abre `config.py` con cualquier editor de texto y reemplaza `TU_API_KEY_AQUI` por la key que copiaste:

```python
API_KEY = "tu_api_key_real_aqui"
```

(Alternativa: exportar `FMP_API_KEY` como variable de entorno.)

## Ejecutar

```bash
python app.py
```

Abre el navegador en http://127.0.0.1:5001

La primera ejecución crea `portfolio.db` (SQLite) automáticamente. Si la API key no está configurada verás un aviso en la terminal y un banner rojo en la página de "Analizar".

## Para volver a abrir otro día

Solo estos comandos (sin reinstalar):

```bash
cd ~/Documents/Claude/Projects/Inversiones
source venv/bin/activate
python app.py
```

Tus datos (transacciones, watchlist) se conservan automáticamente en `portfolio.db`.

## Estructura

```
Inversiones/
├── app.py              # Servidor Flask y rutas
├── models.py           # Modelos SQLAlchemy (transacciones, watchlist)
├── analysis.py         # Lógica de análisis (consume FMP)
├── fmp.py              # Cliente de Financial Modeling Prep
├── strategies.py       # Estrategias predefinidas
├── config.example.py   # Plantilla de configuración
├── config.py           # Tu API key real (NO se sube a Git)
├── requirements.txt
├── templates/          # HTML (Jinja2)
└── static/             # CSS y JS
```

## Estrategias incluidas

1. **Value Investing** — P/E, P/B, ROE, deuda, margen (estilo Graham/Buffett)
2. **Growth Investing** — crecimiento de ingresos, beneficios, ROE, PEG
3. **Dividendos** — yield, payout ratio, ROE, deuda
4. **Calidad** — ROE alto, márgenes altos, baja deuda
5. **Momentum Técnico** — SMA, RSI, tendencia, distancia al máximo

Cada estrategia devuelve un **score 0–100** y una recomendación:
- ≥80 → **COMPRAR**
- ≥60 → Considerar
- ≥40 → Neutral
- <40 → Evitar

## Endpoints API

| Método | URL | Descripción |
|---|---|---|
| GET  | `/api/health` | Comprueba si la API key está configurada |
| GET  | `/api/portfolio` | Datos del portafolio actual |
| POST | `/api/transactions` | Registrar compra/venta |
| GET  | `/api/analyze/<ticker>?strategy=value` | Analizar un ticker |
| POST | `/api/screener` | Evaluar varios tickers (JSON: `{tickers, strategy}`) |
| POST | `/api/watchlist` | Añadir ticker a la watchlist |
| POST | `/api/cache/clear` | Vaciar caché de datos |

## Backup de tus datos

Tu base de datos es un único archivo. Para hacer copia:

```bash
cp ~/Documents/Claude/Projects/Inversiones/portfolio.db ~/Desktop/portfolio_backup_$(date +%Y%m%d).db
```

## Notas

- Los datos provienen de Financial Modeling Prep. No son asesoramiento financiero.
- Las llamadas se cachean 5 minutos para no malgastar tu cuota diaria.
- Para tickers fuera de EE.UU. usa el sufijo de mercado (ej: `BMW.DE`, `SAN.MC`, `VOD.L`).
# Inversiones

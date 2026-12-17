# ==============================================================================
# SOFTWARE VERSION: v8.1
# RELEASE NOTE: CAMPIONATO DEI TERRITORI (CT SALERNO) + SUPPORTO CAMPIONATI SPECIALI
# ==============================================================================

import pandas as pd
from selenium import webdriver
from selenium.webdriver.chrome.options import Options
from selenium.webdriver.common.by import By
from selenium.webdriver.support.ui import WebDriverWait
from selenium.webdriver.support import expected_conditions as EC
from bs4 import BeautifulSoup
import requests
import time
from io import StringIO
from urllib.parse import urljoin, quote
import re 
from datetime import datetime, timedelta
import os
import urllib.request
import urllib.error
import json
import html as html_lib
from concurrent.futures import ThreadPoolExecutor, as_completed
import threading
import logging

logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s [%(levelname)s] %(message)s',
    datefmt='%H:%M:%S'
)

# ================= CONFIGURAZIONE =================
NOME_VISUALIZZATO = "TODIS PASTENA VOLLEY"
APP_VERSION = "v8.1 | Stagione 26/27 🔔"

# FILE DI CACHE DEI RISULTATI SCRAPED
CACHE_FILE = "cache_results.json"
# NUMERO DI THREAD PARALLELI PER IL DETTAGLIO GARE
SCRAPING_MAX_WORKERS = 8

# MESSAGGIO PERSONALIZZATO FOOTER
FOOTER_MSG = "🐾 <span style='color: #d32f2f; font-weight: 900; font-size: 13px; letter-spacing: 1px; text-shadow: 1px 1px 2px rgba(0,0,0,0.1);'>LINCI GO!</span> 🏐"    
                                                                        
TARGET_TEAM_ALIASES =[
    "TODIS PASTENA VOLLEY",
    "TODIS CS PASTENA VOLLEY",
    "TODIS C.S. PASTENA VOLLEY",
    "CS PASTENA"
]

FILE_LANDING = "index.html"      
FILE_MALE = "maschile.html"      
FILE_FEMALE = "femminile.html"   
FILE_GEN_MALE = "generale_m.html"
FILE_GEN_FEMALE = "generale_f.html"
FILE_SCORE = "segnapunti.html"   
FILE_MEDIA = "media.html"        

# URL IMMAGINI
REPO_URL = "https://raw.githubusercontent.com/robertobrigantino-blip/todis-volley/main/"
URL_LOGO = REPO_URL + "logo.jpg"
URL_SPLIT_IMG = REPO_URL + "new_landing_page.jpg"  
URL_SUNDAY_MALE = REPO_URL + "Sunday_Male.png"
URL_SUNDAY_FEMALE = REPO_URL + "Sunday_Female.png"
URL_SUNDAY_ALL = REPO_URL + "Sunday.png"  

# BOTTONI
BTN_ALL_RESULTS = REPO_URL + "all_result.png"
BTN_TODIS_RESULTS = REPO_URL + "todis_result.png"
BTN_SCOREBOARD = REPO_URL + "tabellone_segnapunti.png"
BTN_CALENDAR_EVENTS = REPO_URL + "prossimi_appuntamenti.png"

URL_COUNTER = "https://hits.sh/robertobrigantino-blip.github.io/todis-volley.svg?style=flat&label=VISITE&extraCount=0&color=d32f2f"

# ================= CONFIGURAZIONE ONESIGNAL PUSH =================
# INSERISCI QUI L'APP ID (Può essere reso pubblico senza problemi)
ONESIGNAL_APP_ID = "46ed1099-8b58-4760-abca-646c60822779" 

ONESIGNAL_SCRIPT = f"""
<script src="https://cdn.onesignal.com/sdks/web/v16/OneSignalSDK.page.js" defer></script>
<script>
  window.OneSignalDeferred = window.OneSignalDeferred || [];
  OneSignalDeferred.push(async function(OneSignal) {{
    await OneSignal.init({{
      appId: "{ONESIGNAL_APP_ID}",
      serviceWorkerParam: {{ scope: "/todis-volley/" }},
      serviceWorkerPath: "/todis-volley/sw.js"
    }});
    
    // Mostra il banner di iscrizione alle notifiche se l'utente non ha ancora scelto
    OneSignal.Slidedown.promptPush();
  }});
</script>
"""

# ================= CAMPIONATI (NUOVA STAGIONE) =================
CAMPIONATI_MASCHILI = {}

CAMPIONATI_FEMMINILI = {
    "Serie C S.Femminile": "92741",
    "U17 S.Femminile Gir.C": "94374",
    "U15 S.Femminile Gir.A": "94377",
    "U14 S.Femminile Gir.C": "94385",
}

FINALI_REGIONALI = {}
FASI_FINALI = {}
PLAY_OUT = {}
CAMPIONATI_FINITI = []
CAMPIONATI_AVULSI = {}

# ================= CAMPIONATI SPECIALI (SELEZIONI / TORNEI) =================
CAMPIONATI_SPECIALI = {
    "Campionato Dei Territori": {
        "id": "94072",
        "settore": "femminile",
        "target_aliases": ["CT SALERNO"],
        "badge": "🌟",
        "tab_label": "Territori 🌟",
        "banner_title": "🌟 CAMPIONATO DEI TERRITORI — CT SALERNO 🌟",
        "banner_subtitle": "4 Linci U14 del CS Pastena convocate nella Selezione Provinciale!",
        "banner_style": "background: linear-gradient(135deg, #0277bd 0%, #00acc1 100%);",
        "notifiche_push": True,
        "push_label": "🌟 CT Salerno",
    }
}

ALL_CAMPIONATI = {
    **CAMPIONATI_MASCHILI,
    **CAMPIONATI_FEMMINILI,
    **{k: v["id"] for k, v in CAMPIONATI_SPECIALI.items()},
}

# ================= CONFIGURAZIONE GALLERIA MEDIA =================
GALLERIA_MEDIA = {
    "Serie C S.Femminile": [
        {"type": "image", "url": "https://raw.githubusercontent.com/robertobrigantino-blip/todis-volley/main/Foto/IMG_0091.jpg", "caption": "Vittoria vs Volley Volla"},
        {"type": "image", "url": "https://raw.githubusercontent.com/robertobrigantino-blip/todis-volley/main/Foto/IMG_0093.jpg", "caption": "Vittoria vs Volley Volla"},
    ],
    "U17 S.Femminile Gir.C": [
        {"type": "image", "url": "https://raw.githubusercontent.com/robertobrigantino-blip/todis-volley/main/Foto/IMG_0786.jpg", "caption": "Primi Sorrisi vs A.P.D. Pessy"},
    ],
    "U15 S.Femminile Gir.A": [
        {"type": "image", "url": "https://raw.githubusercontent.com/robertobrigantino-blip/todis-volley/main/Foto/IMG_2015.jpg", "caption": "Formazione U15 2026/27"},
        {"type": "image", "url": "https://raw.githubusercontent.com/robertobrigantino-blip/todis-volley/main/Foto/IMG_1179.jpg", "caption": "Primi Sorrisi vs Volley Project Pontecagnano"},
        {"type": "image", "url": "https://raw.githubusercontent.com/robertobrigantino-blip/todis-volley/main/Foto/IMG_2013.jpg", "caption": "2° Giornata, vittoria vs Embarcadero Fammila Incrocio Pontecagnano"},
    ],
    "U14 S.Femminile Gir.C": [
        {"type": "image", "url": "https://raw.githubusercontent.com/robertobrigantino-blip/todis-volley/main/Foto/IMG_0923.jpg", "caption": "Primi Sorrisi vs Giffoni Futura"},
        {"type": "image", "url": "https://raw.githubusercontent.com/robertobrigantino-blip/todis-volley/main/Foto/Screenshot_20261125_214354_Instagram.jpg", "caption": "2° Giornata, vittoria vs Fratres Donatori Vallo di Diano"},
    ],
    "U12 S.Femminile": [
        {"type": "image", "url": "https://raw.githubusercontent.com/robertobrigantino-blip/todis-volley/main/Foto/IMG_1058.jpg", "caption": "1° Classificate U12 2025"},
        {"type": "image", "url": "https://raw.githubusercontent.com/robertobrigantino-blip/todis-volley/main/Foto/IMG_1161.jpg", "caption": "Premiazione U12 2025"},
        {"type": "image", "url": "https://raw.githubusercontent.com/robertobrigantino-blip/todis-volley/main/Foto/U12_S2026.png", "caption": "1° Classificate U12 2026"},
        {"type": "image", "url": "https://raw.githubusercontent.com/robertobrigantino-blip/todis-volley/main/Foto/IMG_3487.jpg", "caption": "Premiazione U12 2026"},
    ],
    "U13 S.Femminile": [
        {"type": "image", "url": "https://raw.githubusercontent.com/robertobrigantino-blip/todis-volley/main/Foto/IMG_3492.jpg", "caption": "Premiazione U13 2026"},
        {"type": "image", "url": "https://raw.githubusercontent.com/robertobrigantino-blip/todis-volley/main/Foto/IMG_8741.jpg", "caption": "1° Classificate U13 2026"},
    ]
}

# ================= CONFIGURAZIONE SPONSOR LANDING PAGE =================
SPONSORS_ENABLED = True
SPONSORS_TITLE = "I Nostri Sponsor Stagione 26/27"
SPONSOR_LAYOUT_MODE = "carousel"       # Opzioni: "cards" (Main + Griglia), "carousel" (Scorrimento orizzontale), "strip" (Impilati)
SPONSOR_POSITION = "above_social"   # Opzioni: "above_social" (Sotto scelta sezione), "above_choice" (Sopra scelta sezione)
SPONSORS_SHOW_CTA = True
SPONSORS_CTA_EMAIL = "maxbaccaro@libero.it"

# Inserisci qui i tuoi sponsor.
# Se lasci "img_url": "" vuoto, viene generato automaticamente un banner elegante con nome, descrizione e colore.
# Se inserisci un URL immagine (es. REPO_URL + "Sponsor/todis.png"), verrà  mostrato il banner grafico cliccabile.
SPONSORS_LIST = [
    {
        "nome": "Todis Pastena Supermercati",
        "descrizione": "Main Sponsor Ufficiale Via Posidonia, Salerno",
        "tier": "main",
        "img_url": "https://www.todis.it/wp-content/uploads/2026/02/logo-todis.svg?x72032",
        "link_url": "https://www.todis.it/",
        "accent_color": "#d32f2f",
        "active": True
    },
    {
        "nome": "Essenia",
        "descrizione": "University and Enterprise Training Partnership EUTP",
        "tier": "partner",
        "img_url": "https://www.erasmusdays.eu/wp-content/uploads/2026/10/phpb1i8h9h2ja73dJqqt41.jpg",
        "link_url": "https://www.esseniauetp.it/it/",
        "accent_color": "#1e3a8a",
        "active": True
    },
    {
        "nome": "Incontro Immobiliare",
        "descrizione": "Agenzia Immobiliare",
        "tier": "partner",
        "img_url": "https://media.agestaweb.it/siti/01558/public/foto/logo_1.png",
        "link_url": "https://www.incontroimmobiliare.it/web/",
        "accent_color": "#0f766e",
        "active": True
    },
    {
        "nome": "Antica Macelleria Accurso",
        "descrizione": "Gastronomia",
        "tier": "partner",
        "img_url": "https://www.anticamacelleriaccurso.it/img/logo.jpg?1588972525",
        "link_url": "https://www.anticamacelleriaccurso.it/",
        "accent_color": "#b45309",
        "active": True
    },
        {
        "nome": "Sti Polli",
        "descrizione": "Sti Polli il girarrosto che aspettavi!",
        "tier": "partner",
        "img_url": "https://scontent-mxp2-1.xx.fbcdn.net/v/t39.30808-6/903283762_1472477358311265_7775860094785455365_n.avif?stp=dst-jpg_tt6&cstp=mx357x357&ctp=s357x357&_nc_cat=107&_nc_map=urlgen_bucketless&ccb=1-7&_nc_sid=6ee11a&_nc_ohc=fTr2GinDn-YQ7kNvwFNce7k&_nc_oc=AdrrN6icDab3wsAWz7AB6b0kLAQDSs3BIPHL2snKqzp0S7WONy_aqPE3h7XnFdEtjXs&_nc_zt=23&_nc_ht=scontent-mxp2-1.xx&_nc_gid=4S9M_L5wwY_pm7jvGbbSgQ&_nc_ss=782a8&oh=00_AQTZ6tRKgmyOhysHVlhnNEPDlb32Fy_gwyeB-HBlaV30rg&oe=6B0A0096",
        "link_url": "https://www.facebook.com/stipolli/?locale=it_IT",
        "accent_color": "#b45309",
        "active": True
    },
]
def is_target_team(team_name, camp=None):
    """Verifica se team_name appartiene alla società (o alla selezione di un campionato speciale)."""
    if pd.isna(team_name) or not str(team_name).strip():
        return False
    name_clean = str(team_name).upper().strip()
    if camp and camp in CAMPIONATI_SPECIALI:
        aliases = CAMPIONATI_SPECIALI[camp].get("target_aliases", [])
        return any(alias.upper() in name_clean for alias in aliases)
    return any(alias.upper() in name_clean for alias in TARGET_TEAM_ALIASES)

def _is_notifiable_match(row):
    """Verifica se una riga riguarda una squadra monitorata con notifiche attive."""
    camp = row.get('Campionato', '')
    if camp in CAMPIONATI_SPECIALI and not CAMPIONATI_SPECIALI[camp].get("notifiche_push", True):
        return False
    return is_target_team(row.get('Squadra Casa'), camp) or is_target_team(row.get('Squadra Ospite'), camp)

def _get_camp_tab_label(camp):
    """Restituisce l'etichetta compatta per la tab bar (e se è un tab speciale)."""
    if camp in CAMPIONATI_SPECIALI:
        label = CAMPIONATI_SPECIALI[camp].get("tab_label") or camp.split(" S.")[0]
        if camp in CAMPIONATI_FINITI and "🏁" not in label:
            label += " 🏁"
        return label, True
    tab_label = camp.split(" S.")[0]
    if camp in CAMPIONATI_FINITI: tab_label += " 🏁"
    elif camp in FINALI_REGIONALI: tab_label += " 🌟"
    elif camp in FASI_FINALI: tab_label += " 🏆"
    elif camp in PLAY_OUT: tab_label += " 🛡️"
    return tab_label, False

def _render_camp_banner(camp, origin="femminile"):
    """Genera l'eventuale banner celebrativo o di stato in cima alla sezione del campionato."""
    if camp in CAMPIONATI_FINITI:
        img_url = URL_SUNDAY_MALE if (origin == "maschile" or "Maschile" in camp) else URL_SUNDAY_FEMALE
        return (
            f'<div class="season-ended-container"><img src="{img_url}" class="season-ended-img" alt="Stagione Conclusa"></div>'
            f'<div class="fasi-finali-banner" style="background: linear-gradient(135deg, #607d8b 0%, #37474f 100%);">🏁 STAGIONE CONCLUSA 🏁</div>'
        )
    if camp in CAMPIONATI_SPECIALI:
        spec = CAMPIONATI_SPECIALI[camp]
        title = html_lib.escape(spec.get("banner_title", camp))
        subtitle = html_lib.escape(spec.get("banner_subtitle", ""))
        style = spec.get("banner_style", "background: linear-gradient(135deg, #0277bd 0%, #00acc1 100%);")
        sub_html = f'<div class="banner-sub">{subtitle}</div>' if subtitle else ""
        return f'<div class="fasi-finali-banner" style="{style}">{title}{sub_html}</div>'
    if camp in FINALI_REGIONALI:
        return '<div class="fasi-finali-banner" style="background: linear-gradient(135deg, #4a148c 0%, #7b1fa2 100%);">🌟 Fasi Finali Regionali 🌟</div>'
    if camp in FASI_FINALI:
        return '<div class="fasi-finali-banner">🏆 Fasi Finali Provinciali 🏆</div>'
    if camp in PLAY_OUT:
        return '<div class="fasi-finali-banner" style="background: linear-gradient(135deg, #e65100 0%, #ff9800 100%);">🛡️ PLAY OUT 🛡️</div>'
    return ""

# ================= CACHE JSON =================
def _make_cache_key(camp, giornata, casa, ospite):
    """Chiave univoca per ogni incontro."""
    return f"{camp}|{giornata}|{casa}|{ospite}"

def load_cache():
    """Carica la cache dei risultati già scaricati dal disco."""
    if os.path.exists(CACHE_FILE):
        try:
            with open(CACHE_FILE, 'r', encoding='utf-8') as f:
                records = json.load(f)
            cache = {r['_cache_key']: r for r in records if '_cache_key' in r}
            logging.info("💾 Cache caricata: %d gare trovate.", len(cache))
            return cache
        except Exception as e:
            logging.warning("⚠️ Cache non leggibile, si riparte da zero: %s", e)
    return {}

def save_cache(df_ris):
    """Salva il DataFrame dei risultati su disco come cache JSON."""
    if df_ris.empty:
        return
    try:
        records = df_ris.to_dict(orient='records')
        with open(CACHE_FILE, 'w', encoding='utf-8') as f:
            json.dump(records, f, ensure_ascii=False, indent=2, default=str)
        logging.info("💾 Cache aggiornata: %d gare salvate.", len(records))
    except Exception as e:
        logging.warning("⚠️ Errore salvataggio cache: %s", e)

def find_new_results(df_ris, cache):
    """
    Confronta i risultati attuali con la cache precedente.
    Restituisce le righe delle squadre monitorate che hanno appena ottenuto un punteggio.
    """
    new_results = []
    for _, row in df_ris.iterrows():
        key = row.get('_cache_key', '')
        if not row.get('Punteggio'):
            continue
        cached = cache.get(key)
        was_pending = (cached is None) or (not cached.get('Punteggio'))
        if was_pending and _is_notifiable_match(row):
            new_results.append(row)
    if new_results:
        logging.info("🆕 Trovati %d nuovi risultati da notificare.", len(new_results))
    return new_results

# ================= CSS COMUNE TOTALE =================
CSS_BASE = """
<style>
    /* 1. RESET E LAYOUT BASE */
    * { box-sizing: border-box; -webkit-tap-highlight-color: transparent; }
    html, body { height: 100%; margin: 0; padding: 0; font-family: 'Roboto', sans-serif; background-color: #f0f2f5; color: #333; overflow-x: hidden; }
    body { display: flex; flex-direction: column; }

    /* 2. HEADER E NOTIFICA CALENDARIO */
    .app-header { background-color: #d32f2f; color: white; padding: 0 15px; display: flex; align-items: center; justify-content: space-between; box-shadow: 0 2px 5px rgba(0,0,0,0.2); height: 60px; flex-shrink: 0; z-index: 1000; position: sticky; top: 0; }
    .header-left { display: flex; align-items: center; gap: 10px; cursor: pointer; }
    .app-header img.logo-main { height: 40px; width: 40px; border-radius: 50%; border: 2px solid white; object-fit: cover; }
    .app-header h1 { margin: 0; font-size: 13px; text-transform: uppercase; line-height: 1.1; font-weight: 700; }   
    .nav-buttons { display: flex; gap: 8px; align-items: center; }
    .nav-icon-img { height: 42px; width: auto; transition: transform 0.1s; filter: drop-shadow(0 2px 3px rgba(0,0,0,0.3)); cursor: pointer; }
    
    /* MODIFICA V7.2: Ora il contenitore del calendario è sempre visibile */
    .calendar-container { position: relative; display: inline-block; }
    .calendar-container.has-events { animation: pulse-icon 2s infinite; }
    .calendar-container.has-events::after { 
        content: ''; position: absolute; top: 2px; right: 2px; width: 10px; height: 10px; 
        background: #ffeb3b; border-radius: 50%; border: 2px solid #d32f2f; z-index: 11; 
    }
    @keyframes pulse-icon { 0% { transform: scale(1); } 50% { transform: scale(1.08); } 100% { transform: scale(1); } }

    /* BANNERS */
    .fasi-finali-banner {
        background: linear-gradient(135deg, #d32f2f 0%, #ff5252 100%);
        color: white;
        padding: 12px;
        border-radius: 8px;
        margin-top: 5px;
        margin-bottom: 15px;
        font-weight: 800;
        font-size: 13px;
        text-align: center;
        text-transform: uppercase;
        box-shadow: 0 4px 6px rgba(0,0,0,0.1);
        letter-spacing: 1px;
        animation: pulse-banner 2s infinite;
    }
    .fasi-finali-banner .banner-sub {
        font-size: 11px;
        font-weight: 500;
        text-transform: none;
        letter-spacing: 0.2px;
        margin-top: 4px;
        opacity: 0.95;
    }
    @keyframes pulse-banner { 0% { transform: scale(1); } 50% { transform: scale(1.01); } 100% { transform: scale(1); } }
    
    .season-ended-container { text-align: center; margin: 5px 0 15px 0; }
    .season-ended-img { width: 100%; max-width: 450px; height: auto; border-radius: 12px; box-shadow: 0 6px 15px rgba(0,0,0,0.2); }

    /* 3. LANDING PAGE, SPONSOR E DISCLAIMER */
    .landing-container { flex: 1; display: flex; flex-direction: column; justify-content: flex-start; align-items: center; gap: 8px; padding: 10px 0 14px 0; overflow-y: auto; -webkit-overflow-scrolling: touch; }
    .instruction-text { font-weight: 700; color: #555; font-size: 11px; text-transform: uppercase; margin: 0; }
    .choice-card { position: relative; width: 92%; max-width: 450px; display: flex; justify-content: center; align-items: center; flex-shrink: 0; }
    .choice-img { width: 100%; height: auto; max-height: 54vh; object-fit: contain; display: block; border-radius: 15px; box-shadow: 0 4px 15px rgba(0,0,0,0.2); }
    .click-overlay { position: absolute; top: 0; left: 0; width: 100%; height: 100%; display: flex; border-radius: 15px; overflow: hidden; }
    .click-area { width: 50%; height: 100%; cursor: pointer; }

    /* SPONSOR BANNERS (COMPACT) */
    .sponsors-section { width: 92%; max-width: 450px; margin: 0 auto; flex-shrink: 0; }
    .sponsors-header { display: flex; align-items: center; justify-content: space-between; margin-bottom: 5px; padding: 0 2px; }
    .sponsors-title { font-size: 9px; font-weight: 800; text-transform: uppercase; letter-spacing: 0.7px; color: #777; margin: 0; }
    .sponsors-cta-link { font-size: 9px; font-weight: 700; color: #d32f2f; text-decoration: none; }
    .sponsors-cta-link:hover { text-decoration: underline; }
    .sponsor-card { display: block; text-decoration: none; background: #ffffff; border: 1px solid #e5e7eb; border-radius: 9px; overflow: hidden; box-shadow: 0 1px 4px rgba(0,0,0,0.05); transition: transform 0.15s ease, box-shadow 0.15s ease; color: inherit; }
    .sponsor-card:active { transform: scale(0.985); }
    .sponsor-card-main { margin-bottom: 6px; }
    .sponsor-card-main .sponsor-img { width: 100%; max-height: 58px; object-fit: cover; display: block; }
    .sponsor-grid { display: grid; grid-template-columns: repeat(2, minmax(0, 1fr)); gap: 6px; }
    .sponsor-strip { display: flex; flex-direction: column; gap: 5px; }
    .sponsor-card-partner .sponsor-img { width: 100%; height: 40px; object-fit: contain; background: #ffffff; padding: 4px; display: block; }
    .sponsor-strip .sponsor-card-partner .sponsor-img { height: 46px; }
    .sponsor-fallback { padding: 5px 8px; display: flex; flex-direction: column; justify-content: center; min-height: 40px; position: relative; background: #ffffff; }
    .sponsor-card-main .sponsor-fallback { padding: 6px 10px; min-height: 44px; }
    .sponsor-tier-label { font-size: 8px; font-weight: 800; text-transform: uppercase; letter-spacing: 0.5px; margin-bottom: 1px; line-height: 1.1; }
    .sponsor-name { font-size: 11px; font-weight: 800; color: #111827; line-height: 1.15; white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }
    .sponsor-card-main .sponsor-name { font-size: 12px; }
    .sponsor-desc { font-size: 9px; color: #6b7280; margin-top: 1px; line-height: 1.2; white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }
    .sponsor-marquee-wrap { overflow: hidden; width: 100%; border-radius: 9px; }
    .sponsor-marquee-track { display: flex; gap: 6px; width: max-content; animation: sponsorMarquee 22s linear infinite; }
    .sponsor-marquee-track:hover { animation-play-state: paused; }
    .sponsor-marquee-item { width: 145px; flex-shrink: 0; }
    @keyframes sponsorMarquee { 0% { transform: translateX(0); } 100% { transform: translateX(-50%); } }

    .social-section { text-align: center; margin: 4px 0; flex-shrink: 0; } 
    .social-icons { display: flex; justify-content: center; gap: 30px; }
    .social-icon-img { width: 34px; height: 34px; }
    
    /* DISCLAIMER FIPAV */
    .disclaimer-box { font-size: 9px; color: #888; text-align: center; margin: 4px 20px 5px 20px; line-height: 1.3; font-weight: 400; max-width: 500px; flex-shrink: 0; }

    /* 4. MENU TABS */
    .tab-bar { background-color: white; display: flex; overflow-x: auto; white-space: nowrap; position: sticky; top: 60px; z-index: 99; box-shadow: 0 2px 5px rgba(0,0,0,0.05); border-bottom: 1px solid #eee; flex-shrink: 0; scrollbar-width: none; }
    .tab-bar::-webkit-scrollbar { display: none; } 
    .tab-btn { flex: 1; padding: 10px 4px; text-align: center; background: none; border: none; font-size: 10px; font-weight: 700; color: #666; border-bottom: 3px solid transparent; cursor: pointer; min-width: 60px; text-transform: uppercase; letter-spacing: -0.3px; }
    .tab-btn.active { color: #d32f2f; border-bottom: 3px solid #d32f2f; font-weight: bold; }
    .tab-btn.tab-special { color: #0277bd; }
    .tab-btn.tab-special.active { color: #0277bd; border-bottom: 3px solid #0277bd; }
    
    /* 5. TABELLE CLASSIFICA */
    .tab-content { display: none; padding: 15px; width: 100%; max-width: 800px; margin: 0 auto; animation: fadeIn 0.3s; }
    .tab-content.active { display: block; }
    @keyframes fadeIn { from { opacity: 0; } to { opacity: 1; } }
    h2 { color: #d32f2f; font-size: 16px; border-left: 4px solid #d32f2f; padding-left: 8px; margin-top: 15px; margin-bottom: 12px; }

    .table-card { background: white; border-radius: 8px; overflow: hidden; box-shadow: 0 1px 3px rgba(0,0,0,0.1); margin-bottom: 20px; width: 100%; }
    .table-scroll { overflow-x: auto; -webkit-overflow-scrolling: touch; width: 100%; }
    table { width: 100%; border-collapse: collapse; font-size: 11px; table-layout: fixed; }
    th, td { padding: 8px 4px; text-align: center; border-bottom: 1px solid #f0f0f0; }
    th { background-color: #ffebee; color: #c62828; font-weight: bold; text-transform: uppercase; font-size: 10px; }
    th:nth-child(1), td:nth-child(1) { width: 30px; }
    th:nth-child(2), td:nth-child(2) { width: 120px; text-align: left; position: sticky; left: 0; background-color: white; z-index: 10; border-right: 1px solid #eee; white-space: normal; word-wrap: break-word; line-height: 1.2; }
    th:nth-child(3), td:nth-child(3) { width: 35px; font-weight: 800; background-color: #fafafa; }
    th:not(:nth-child(-n+3)), td:not(:nth-child(-n+3)) { width: 28px; font-size: 9px; }
    .my-team-row td { background-color: #fff3e0 !important; font-weight: bold; }
    .my-team-row td:nth-child(2) { background-color: #fff3e0 !important; }

    /* 6. MATCH CARDS */
    .match-card { background: white; border-radius: 8px; padding: 12px; margin-bottom: 15px; box-shadow: 0 1px 3px rgba(0,0,0,0.1); border-left: 4px solid #ddd; position: relative; width: 100%; }
    .match-card.win { border-left-color: #2e7d32; } .match-card.loss { border-left-color: #c62828; } .match-card.upcoming { border-left-color: #ff9800; } 
    .match-header { display: flex; align-items: center; gap: 8px; font-size: 11px; color: #666; margin-bottom: 10px; border-bottom: 1px solid #f5f5f5; padding-bottom: 5px; }
    .team-row { display: flex; justify-content: space-between; align-items: center; width: 100%; gap: 10px; margin-bottom: 8px; }
    .team-info { flex: 1; min-width: 0; font-size: 14px; line-height: 1.2; white-space: normal; word-wrap: break-word; }
    .my-team-text { color: #d32f2f; font-weight: 700; }
    .scores-wrapper { display: flex !important; flex-direction: row !important; align-items: center !important; gap: 6px; flex-shrink: 0; }
    .partials-inline { display: flex !important; flex-direction: row !important; gap: 3px; }
    .partial-badge { width: 22px; height: 22px; background-color: #7986cb; color: white; border-radius: 4px; display: flex; align-items: center; justify-content: center; font-size: 9px; font-weight: bold; flex-shrink: 0; }
    .set-total { width: 26px; height: 26px; border-radius: 4px; display: flex; align-items: center; justify-content: center; color: white; font-weight: bold; font-size: 14px; flex-shrink: 0; }
    .bg-green { background-color: #2e7d32; } .bg-red { background-color: #c62828; } .bg-gray { background-color: #78909c; }

    .match-footer { margin-top: 8px; padding-top: 8px; border-top: 1px solid #f5f5f5; display: flex; flex-wrap: wrap; align-items: center; justify-content: space-between; }
    .gym-name { font-size: 9px; color: #666; width: 100%; margin-bottom: 5px; flex: 1; }
    .action-buttons { display: flex; gap: 5px; justify-content: flex-end; }
    .btn { text-decoration: none; padding: 4px 8px; border-radius: 12px; font-size: 9px; font-weight: bold; display: flex; align-items: center; gap: 3px; border: 1px solid transparent; }
    .btn-map { background-color: #e3f2fd; color: #1565c0; border-color: #bbdefb; }
    .btn-cal { background-color: #f3e5f5; color: #7b1fa2; border-color: #e1bee7; } .btn-wa { background-color: #e8f5e9; color: #2e7d32; border-color: #c8e6c9; } 

    /* 7. MODALI E CONTROLLI */
    .modal-overlay { position: fixed; top: 0; left: 0; width: 100%; height: 100%; background: rgba(0,0,0,0.6); z-index: 2000; display: none; align-items: center; justify-content: center; backdrop-filter: blur(2px); }
    .modal-content { background: white; width: 90%; max-width: 400px; max-height: 80vh; border-radius: 12px; padding: 15px; overflow-y: auto; position: relative; }
    .modal-header { display: flex !important; flex-direction: row !important; justify-content: space-between !important; align-items: center !important; border-bottom: 1px solid #eee; padding-bottom: 10px; margin-bottom: 15px; width: 100%; }
    .modal-title { font-size: 16px; font-weight: bold; color: #d32f2f; margin: 0; }
    .close-btn { background: #eee; border: none; font-size: 22px; padding: 2px 10px; border-radius: 6px; color: #333; cursor: pointer; line-height: 1; }

    .calendar-controls { display: flex; gap: 8px; margin-bottom: 12px; justify-content: flex-end; position: relative; z-index: 10; }
    .btn-tool { font-size: 10px; padding: 6px 12px; background: #fff; border: 1px solid #ccc; border-radius: 15px; cursor: pointer; color: #555; font-weight: bold; transition: 0.2s; z-index: 11; }
    .btn-tool.active { background: #d32f2f; color: white; border-color: #d32f2f; }

    /* MEDIA GALLERY CSS */
    .media-section-title { background: linear-gradient(135deg, #d32f2f 0%, #ff5252 100%); color: white; padding: 10px 15px; margin: 20px 15px 5px 15px; border-radius: 8px; font-weight: 800; font-size: 14px; text-transform: uppercase; box-shadow: 0 4px 6px rgba(0,0,0,0.1); display: flex; align-items: center; justify-content: center; }
    .empty-media { text-align: center; padding: 20px; color: #888; font-size: 12px; font-style: italic; background: #fff; border-radius: 8px; margin: 5px 15px 20px 15px; box-shadow: 0 1px 3px rgba(0,0,0,0.05); }
    .media-grid { display: grid; grid-template-columns: repeat(auto-fill, minmax(280px, 1fr)); gap: 15px; padding: 10px 15px 25px 15px; max-width: 900px; margin: 0 auto; }
    .media-card { background: white; border-radius: 12px; overflow: hidden; box-shadow: 0 4px 10px rgba(0,0,0,0.1); transition: transform 0.2s; }
    .media-card:hover { transform: translateY(-3px); box-shadow: 0 6px 15px rgba(0,0,0,0.15); }
    .media-card .video-wrapper { position: relative; padding-bottom: 56.25%; height: 0; }
    .media-card .video-wrapper iframe { position: absolute; top: 0; left: 0; width: 100%; height: 100%; border: none; }
    .media-card .ig-wrapper { position: relative; padding-bottom: 125%; height: 0; background: #fff; }
    .media-card .ig-wrapper iframe { position: absolute; top: 0; left: 0; width: 100%; height: 100%; border: none; }
    .media-card .img-wrapper { width: 100%; height: 250px; background: #eee; }
    .media-card .img-wrapper img { width: 100%; height: 100%; object-fit: contain; background: #fafafa; }
    .media-caption { padding: 12px; background: #fff; border-top: 1px solid #f0f0f0; text-align: center; font-weight: bold; color: #d32f2f; font-size: 13px; text-transform: uppercase; }

    /* 8. INSTALL POPUPS */
    .install-popup { position: fixed; bottom: 20px; left: 50%; transform: translateX(-50%); background: white; padding: 20px; border-radius: 15px; box-shadow: 0 10px 30px rgba(0,0,0,0.4); z-index: 5000; width: 85%; max-width: 350px; text-align: center; display: none; border: 3px solid #d32f2f; animation: slideUp 0.5s ease-out; }
    @keyframes slideUp { from { transform: translate(-50%, 150%); } to { transform: translate(-50%, 0); } }
    .btn-install-app { background: #d32f2f; color: white; border: none; padding: 12px; border-radius: 8px; font-weight: bold; width: 100%; margin: 10px 0; font-size: 14px; cursor: pointer; }
    .btn-close-popup { background: none; border: none; color: #999; text-decoration: underline; font-size: 12px; cursor: pointer; }

    /* 9. FOOTER E PRINT */
    .footer-counter { text-align: center; padding: 8px 0; background: white; border-top: 1px solid #eee; flex-shrink: 0; width: 100%; margin-top: auto;}
    .footer-msg { font-size: 10px; color: #d32f2f; margin: 0; font-weight: bold; }

    @media print {
        html, body { height: auto !important; overflow: visible !important; display: block !important; background: white !important; }
        .app-header, .tab-bar, .calendar-controls, .footer-counter, .install-popup, .btn-map, .btn-cal, .btn-wa, .close-btn { display: none !important; }
        .tab-content { display: none !important; }
        .tab-content.active { display: block !important; width: 100% !important; height: auto !important; }
        .match-card { page-break-inside: avoid; border: 1px solid #ccc !important; }
    }
</style>

<script>
    /* FUNZIONI GENERALI */
    function closePopup(id) { document.getElementById(id).style.display = 'none'; }
    function openModal() { document.getElementById('modal-overlay').style.display = 'flex'; }
    function closeModal() { document.getElementById('modal-overlay').style.display = 'none'; }
    function printCalendar() { window.print(); }

    function openTab(tabIndex) {
        var contents = document.getElementsByClassName("tab-content");
        for (var i = 0; i < contents.length; i++) contents[i].classList.remove("active");
        var buttons = document.getElementsByClassName("tab-btn");
        for (var i = 0; i < buttons.length; i++) buttons[i].classList.remove("active");
        document.getElementById("content-" + tabIndex).classList.add("active");
        document.getElementById("btn-" + tabIndex).classList.add("active");
    }

    function tornaAlSettore() {
        const urlParams = new URLSearchParams(window.location.search);
        const origin = urlParams.get('from');
        if (origin === 'maschile') window.location.href = "maschile.html";
        else if (origin === 'femminile') window.location.href = "femminile.html";
        else window.location.href = "index.html";
    }

    var originalOrder = {};
    function toggleSort(tabId) {
        const container = document.getElementById('calendar-container-' + tabId);
        const btn = document.getElementById('btn-sort-' + tabId);
        const isSorted = btn.getAttribute('data-sorted') === 'true';
        if (!originalOrder[tabId]) originalOrder[tabId] = container.innerHTML;
        if (!isSorted) {
            const cards = Array.from(container.querySelectorAll('.match-card'));		
            container.querySelectorAll('h3').forEach(h => h.style.display = 'none');
            cards.sort((a, b) => (a.getAttribute('data-date-iso') || '9999').localeCompare(b.getAttribute('data-date-iso') || '9999'));
            container.innerHTML = "";
            cards.forEach(card => container.appendChild(card));
            btn.innerHTML = "🔢 Per Turno";
            btn.setAttribute('data-sorted', 'true');
            btn.classList.add('active');
        } else {
            container.innerHTML = originalOrder[tabId];
            btn.innerHTML = "📅 Per Data";
            btn.setAttribute('data-sorted', 'false');
            btn.classList.remove('active');
        }
    }

    /* PWA & INSTALLAZIONE */
    async function triggerAndroidInstall() {
        if (window.deferredPrompt) {
            window.deferredPrompt.prompt();
            await window.deferredPrompt.userChoice;
            window.deferredPrompt = null;
            closePopup('android-popup');
        } else {
            alert("Usa il menu di Chrome (3 puntini) e seleziona 'Installa App'.");
        }
    }

    window.onload = function() {
        // Pop-up installazione logica
        window.addEventListener('beforeinstallprompt', (e) => {
            e.preventDefault();
            window.deferredPrompt = e;
            if (!/iphone|ipad|ipod/.test(window.navigator.userAgent.toLowerCase())) {
                // Ritardo 5 secondi per non confliggere con OneSignal
                setTimeout(() => { 
                    const p = document.getElementById('android-popup');
                    if(p) p.style.display = 'block'; 
                }, 5000);
            }
        });

        const isIos = /iphone|ipad|ipod/.test(window.navigator.userAgent.toLowerCase());
        const isStandalone = window.navigator.standalone === true;
        if (isIos && !isStandalone) {
            setTimeout(() => { 
                const p = document.getElementById('ios-popup');
                if(p) p.style.display = 'block'; 
            }, 5000);
        }

        // LOGICA NOTIFICHE CALENDARIO
        if (document.title.includes("Maschile") || document.title.includes("Femminile") || document.title.includes("Campionati") || document.title.includes("Risultati")) {
            const today = new Date(); today.setHours(0,0,0,0);
            let nextMatches = {};
            document.querySelectorAll('.match-card.upcoming').forEach(card => {
                if(card.getAttribute('data-my-team') === 'true') {	 
                    const dateStr = card.getAttribute('data-date-iso');
                    const campName = card.getAttribute('data-camp'); 
                    const parts = dateStr.split('-');
                    const matchDate = new Date(parts[0], parts[1]-1, parts[2]);
                    if (matchDate >= today) {
                        if (!nextMatches[campName] || matchDate < nextMatches[campName].date) {
                            nextMatches[campName] = { date: matchDate, html: card.outerHTML };
                        }
                    }
                }
            });
            let popupHTML = "";
            for (const [camp, data] of Object.entries(nextMatches)) {
                const campPulito = camp.replace(' S.Femminile', '').replace(' S.Maschile', '');
                popupHTML += `<h3 style="color:#d32f2f; font-size:14px; margin-top:10px; border-bottom:1px solid #eee">🏆 ${campPulito}</h3>` + data.html;			   
            }
            if (popupHTML !== "") {
                const modalBody = document.getElementById('modal-body');										 
                if(modalBody) {
                    modalBody.innerHTML = popupHTML;							 
                    const btnCal = document.getElementById('btn-calendar');
                    if(btnCal) {
                                                              
                        btnCal.classList.add('has-events'); // ATTIVA PALLINO
                    }
                }
            } else {
                // STATO VUOTO: se non ci sono match futuri
                const modalBody = document.getElementById('modal-body');										 
                if(modalBody) {
                    modalBody.innerHTML = '<div style="text-align:center; padding:30px 10px; color:#888; font-style:italic;">Nessun prossimo appuntamento in programma. 😴</div>';
                }
            }
        }
    };
</script>
"""

# HTML DI INSTALLAZIONE DA INCLUDERE IN TUTTE LE PAGINE
INSTALL_POPUPS_HTML = """
<!-- POPUP ANDROID -->
<div id="android-popup" class="install-popup">
    <div style="font-weight:bold; font-size:16px; margin-bottom:5px;">Installa l'App Todis Volley</div>
    <div style="font-size:13px; color:#555;">Accedi ai risultati più velocemente e usa l'app a tutto schermo!</div>
    <button class="btn-install-app" onclick="triggerAndroidInstall()">INSTALLA ORA</button>
    <button class="btn-close-popup" onclick="closePopup('android-popup')">Magari più tardi</button>
</div>

<!-- POPUP IOS -->
<div id="ios-popup" class="install-popup">
    <div style="font-weight:bold; font-size:16px; margin-bottom:5px;">Installa su iPhone</div>
    <div style="font-size:13px; color:#555; margin-bottom:10px;">
        1. Premi il tasto <b>Condividi</b> <span style="font-size:18px">📤</span> (in basso al centro)<br>
        2. Scorri e seleziona <b>"Aggiungi alla schermata Home"</b> <span style="font-size:18px">➕</span>
    </div>
    <button class="btn-install-app" onclick="closePopup('ios-popup')">HO CAPITO</button>
</div>
"""

SCOREBOARD_CODE = """
<style>
    body { background-color: #121212; color: white; overflow: hidden; margin: 0; padding: 0; }
    .rotate-overlay { display: none; position: fixed; top: 0; left: 0; width: 100%; height: 100%; background: #111; z-index: 9999; flex-direction: column; justify-content: center; align-items: center; text-align: center; color: white; }
    @media (orientation: portrait) { .rotate-overlay { display: flex; } .sb-container { display: none; } }
    .sb-container { display: grid; grid-template-columns: 1fr 180px 1fr; height: 100vh; width: 100vw; }
    .team-panel { display: flex; flex-direction: column; justify-content: center; align-items: center; position: relative; cursor: pointer; transition: background 0.2s; }
    .team-home { background-color: #1e3a8a; border-right: 2px solid #333; }
    .team-guest { background-color: #b91c1c; border-left: 2px solid #333; }
    .team-home:active, .team-guest:active { opacity: 0.9; }
    .team-name-input { background: transparent; border: none; color: rgba(255,255,255,0.8); font-size: 24px; font-weight: bold; text-align: center; width: 80%; margin-bottom: 10px; text-transform: uppercase; }
    .score-display { font-size: 180px; font-weight: 800; line-height: 1; user-select: none; }
    .service-ball { font-size: 30px; position: absolute; top: 20px; opacity: 0.1; transition: opacity 0.3s; }
    .serving .service-ball { opacity: 1; }
    .center-panel { background-color: #222; display: flex; flex-direction: column; justify-content: space-between; align-items: center; padding: 10px 5px; }
    .sets-box { text-align: center; margin-top: 5px; }
    .sets-label { font-size: 10px; color: #888; letter-spacing: 2px; }
    .sets-score { font-size: 35px; font-weight: bold; color: #fff; }
    .current-set-badge { background: #d32f2f; padding: 2px 8px; border-radius: 4px; font-size: 12px; margin-top: 5px; }
    .timer-box { text-align: center; }
    .timer-val { font-size: 28px; font-family: monospace; font-weight: bold; color: #fbbf24; }
    .btn-timer { background: #444; border: none; color: white; padding: 5px 15px; border-radius: 5px; margin-top: 5px; cursor: pointer; }
    .controls-bottom { display: flex; flex-direction: column; gap: 8px; width: 90%; margin-bottom: 10px; }
    .btn-ctrl { padding: 8px; border: none; border-radius: 5px; font-weight: bold; cursor: pointer; width: 100%; color: white; font-size: 12px; text-decoration: none; text-align: center; display: block; box-sizing: border-box; font-family: inherit; }
    .btn-reset { background: #546e7a; }
    .btn-exit { background: #333; border: 1px solid #555; }
    .btn-fs { background: #000; border: 1px solid #444; }
    .fine-tune { display: flex; gap: 20px; margin-top: 10px; }
    .btn-tune { width: 40px; height: 40px; border-radius: 50%; border: 2px solid rgba(255,255,255,0.3); background: transparent; color: white; font-size: 20px; cursor: pointer; }
</style>
<div class="rotate-overlay"><div style="font-size: 50px;">🔄</div><h2>Ruota il dispositivo</h2><p>Il segnapunti funziona in orizzontale</p></div>
<div class="sb-container">
    <div class="team-panel team-home" id="colHome" onclick="addPoint('Home')">
        <div class="service-ball">🏐</div>
        <input type="text" class="team-name-input" value="CASA">
        <div class="score-display" id="scoreHome">0</div>
        <div class="fine-tune">
            <button class="btn-tune" onclick="adjScore('Home', -1); event.stopPropagation()">-</button>
            <button class="btn-tune" onclick="adjScore('Home', 1); event.stopPropagation()">+</button>
        </div>
    </div>
    <div class="center-panel">
        <div class="sets-box"><div class="sets-label">SETS</div><div class="sets-score"><span id="setsHome">0</span> - <span id="setsGuest">0</span></div><div class="current-set-badge" id="setNum">SET 1</div></div>
        <div class="timer-box"><div class="timer-val" id="timer">00:00</div><button class="btn-timer" onclick="toggleTimer()" id="btnTimer">START</button></div>
        <div class="controls-bottom">
            <button class="btn-ctrl" style="background:#2e7d32;" onclick="setServiceManual()">Battuta</button>
            <button class="btn-ctrl btn-fs" onclick="toggleFullScreen()">⛶ Full</button>
            <button class="btn-ctrl btn-reset" onclick="resetMatch()">Reset</button>
            <a href="index.html" class="btn-ctrl btn-exit">Esci</a>
        </div>
    </div>
    <div class="team-panel team-guest" id="colGuest" onclick="addPoint('Guest')">
        <div class="service-ball">🏐</div>
        <input type="text" class="team-name-input" value="OSPITI">
        <div class="score-display" id="scoreGuest">0</div>
        <div class="fine-tune">
            <button class="btn-tune" onclick="adjScore('Guest', -1); event.stopPropagation()">-</button>
            <button class="btn-tune" onclick="adjScore('Guest', 1); event.stopPropagation()">+</button>
        </div>
    </div>
</div>
<script>
    let scoreH = 0, scoreG = 0; let setsH = 0, setsG = 0; let currentSet = 1; let timerInt = null; let seconds = 0; let serving = null; 
    async function lockScreen() { try { await navigator.wakeLock.request('screen'); } catch(e){} }
    document.addEventListener('click', lockScreen, {once:true});
    function toggleFullScreen() { if (!document.fullscreenElement) { document.documentElement.requestFullscreen().catch(e => { console.log(e); }); } else { if (document.exitFullscreen) document.exitFullscreen(); } }
    function addPoint(team) { if(team === 'Home') scoreH++; else scoreG++; serving = team; updateUI(); checkSetWin(); }
    function adjScore(team, delta) { if(team === 'Home') scoreH = Math.max(0, scoreH + delta); else scoreG = Math.max(0, scoreG + delta); updateUI(); }
    function setServiceManual() { if (serving === 'Home') serving = 'Guest'; else serving = 'Home'; updateUI(); }
    function checkSetWin() {
        let limit = (currentSet === 5) ? 15 : 25;
        if ((scoreH >= limit && scoreH >= scoreG + 2) || (scoreG >= limit && scoreG >= scoreH + 2)) {
            let winner = (scoreH > scoreG) ? "CASA" : "OSPITI";
            setTimeout(() => {
                if (confirm(`SET TERMINATO!\\nVince: ${winner}\\n\\nIniziare il prossimo set?`)) {
                    if (scoreH > scoreG) setsH++; else setsG++;
                    if (setsH === 3 || setsG === 3) { alert(`PARTITA FINITA!\\nVince: ${winner}`); } 
                    else { currentSet++; scoreH = 0; scoreG = 0; stopTimer(); seconds = 0; updateTimer(); updateUI(); }
                }
            }, 100);
        }
    }
    function resetMatch() { if(!confirm("Sicuro di voler azzerare tutto?")) return; scoreH = 0; scoreG = 0; setsH = 0; setsG = 0; currentSet = 1; seconds = 0; stopTimer(); updateTimer(); updateUI(); }
    function updateUI() {
        document.getElementById('scoreHome').innerText = scoreH; document.getElementById('scoreGuest').innerText = scoreG;
        document.getElementById('setsHome').innerText = setsH; document.getElementById('setsGuest').innerText = setsG;
        document.getElementById('setNum').innerText = "SET " + currentSet;
        document.getElementById('colHome').classList.remove('serving'); document.getElementById('colGuest').classList.remove('serving');
        if(serving) document.getElementById('col' + serving).classList.add('serving');
    }
    function toggleTimer() { if(timerInt) stopTimer(); else startTimer(); }
    function startTimer() { document.getElementById('btnTimer').innerText = "STOP"; document.getElementById('btnTimer').style.background = "#d32f2f"; timerInt = setInterval(() => { seconds++; updateTimer(); }, 1000); }
    function stopTimer() { clearInterval(timerInt); timerInt = null; document.getElementById('btnTimer').innerText = "START"; document.getElementById('btnTimer').style.background = "#444"; }
    function updateTimer() { const m = Math.floor(seconds / 60).toString().padStart(2, '0'); const s = (seconds % 60).toString().padStart(2, '0'); document.getElementById('timer').innerText = `${m}:${s}`; }
</script>
"""

# ================= HELPER FUNCTIONS =================
def create_google_calendar_link(row):
    if not row['DataISO']: return ""
    title = quote(f"🏐 {row['Squadra Casa']} vs {row['Squadra Ospite']}")
    location = quote(row['Impianto']) if row['Impianto'] else ""
    time_match = re.search(r'⏰\s*(\d{1,2}[:\.]\d{2})', row['Data'])
    if time_match:
        ora_str = time_match.group(1).replace('.', ':')
        try:
            dt_start = datetime.strptime(f"{row['DataISO']} {ora_str}", "%Y-%m-%d %H:%M")
            dt_end = dt_start + timedelta(hours=2)
            dates = f"{dt_start.strftime('%Y%m%dT%H%M00')}/{dt_end.strftime('%Y%m%dT%H%M00')}"
        except: dates = f"{row['DataISO'].replace('-','')}T120000/{row['DataISO'].replace('-','')}T140000"
    else:
        date_clean = row['DataISO'].replace('-', '')
        dates = f"{date_clean}/{date_clean}"
    return f"https://www.google.com/calendar/render?action=TEMPLATE&text={title}&dates={dates}&location={location}&details=Campionato+{quote(row['Campionato'])}"

def create_whatsapp_link(row):
    if row['Punteggio']:
        text = f"🏐 *Risultato {row['Campionato']}*\n{row['Squadra Casa']} {row['Set Casa']} - {row['Set Ospite']} {row['Squadra Ospite']}"
    else:
        text = f"📅 *Gara {row['Campionato']}*\n{row['Data']}\n📍 {row['Impianto']}\n{row['Squadra Casa']} vs {row['Squadra Ospite']}"
    return f"https://wa.me/?text={quote(text)}"

# ================= NOTIFICHE PUSH ONESIGNAL =================
def send_push_notification(title, message):
    app_id = ONESIGNAL_APP_ID
    api_key = os.environ.get('ONESIGNAL_API_KEY')

    if not api_key:
        logging.warning("⚠️ ONESIGNAL_API_KEY non impostata, notifica push saltata.")
        return

    payload = {
        "app_id": app_id,
        "included_segments": ["Subscribed Users"],
        "headings": {"en": title, "it": title},
        "contents": {"en": message, "it": message}
    }

    req = urllib.request.Request('https://onesignal.com/api/v1/notifications', method='POST')
    req.add_header('Content-Type', 'application/json; charset=utf-8')
    req.add_header('Authorization', f'Basic {api_key}')

    try:
        jsondata = json.dumps(payload).encode('utf-8')
        with urllib.request.urlopen(req, jsondata, timeout=15) as resp:
            body = json.loads(resp.read().decode('utf-8'))
        recipients = body.get('recipients', 0)
        notif_id = body.get('id', 'n/d')
        if recipients == 0:
            logging.warning("Push inviata ma 0 destinatari (nessun browser iscritto). ID=%s", notif_id)
        else:
            logging.info("✅ Push inviata a %d dispositivo/i. ID=%s | Titolo: %s", recipients, notif_id, title)
    except urllib.error.HTTPError as e:
        body_err = e.read().decode('utf-8', errors='replace')
        try:
            err_detail = json.loads(body_err).get('errors', body_err)
        except Exception:
            err_detail = body_err[:300]
        logging.error("⚠️ Errore HTTP %d OneSignal: %s", e.code, err_detail)
    except Exception as e:
        logging.error("⚠️ Errore nell'invio della notifica push: %s", e)

# ================= GENERATORE HTML CARD =================
def crea_card_html(r, camp, is_focus_mode=False):
    is_home = is_target_team(r['Squadra Casa'], camp)
    is_away = is_target_team(r['Squadra Ospite'], camp)
    is_my_match = is_home or is_away
    
    cs = 'class="team-info my-team-text"' if is_home else 'class="team-info"'
    os = 'class="team-info my-team-text"' if is_away else 'class="team-info"'
    
    status_class = "upcoming"
    if camp in CAMPIONATI_FINITI and not r['Punteggio']:
        status_class = "played"
        
    sc_val = r['Set Casa'] if r['Set Casa'] else "-"
    so_val = r['Set Ospite'] if r['Set Ospite'] else "-"

    if r['Punteggio']:
        try:
            sc, so = int(r['Set Casa']), int(r['Set Ospite'])
            bg_c = "bg-green" if sc > so else "bg-red"
            bg_o = "bg-green" if so > sc else "bg-red"
            if is_my_match:
                status_class = "win" if ((is_home and sc > so) or (is_away and so > sc)) else "loss"
            else:
                status_class = "played"
                bg_c, bg_o = "bg-gray", "bg-gray"

            if r['Parziali'] and str(r['Parziali']).strip():
                matches = re.findall(r'(\d+)\s*-\s*(\d+)', str(r['Parziali']))
                if matches:
                    partials_c = "".join([f'<div class="partial-badge">{p[0]}</div>' for p in matches])
                    partials_o = "".join([f'<div class="partial-badge">{p[1]}</div>' for p in matches])
                    sc_val = f'<div class="scores-wrapper"><div class="partials-inline">{partials_c}</div><div class="set-total {bg_c}">{sc}</div></div>'
                    so_val = f'<div class="scores-wrapper"><div class="partials-inline">{partials_o}</div><div class="set-total {bg_o}">{so}</div></div>'
        except: status_class = "played"
    
    lnk_wa = create_whatsapp_link(r)
    lnk_cal = create_google_calendar_link(r) if not r['Punteggio'] else ""
    lnk_map = r['Maps']
    
    btns_html = ""
    if lnk_map: btns_html += f'<a href="{lnk_map}" target="_blank" class="btn btn-map">📍 Mappa</a>'
    if is_my_match or not is_focus_mode:
        if lnk_cal and camp not in CAMPIONATI_FINITI: 
            btns_html += f'<a href="{lnk_cal}" target="_blank" class="btn btn-cal">📅</a>'
        if lnk_wa: btns_html += f'<a href="{lnk_wa}" target="_blank" class="btn btn-wa">💬</a>'

    return f"""
    <div class="match-card {status_class}" data-date-iso="{r['DataISO']}" data-camp="{camp}" data-my-team="{str(is_my_match).lower()}">
        <div class="match-header">
            <span class="date-badge">📅 {r['Data']}</span> <span>|</span> <span>{r['Giornata']}</span>
        </div>
        <div class="teams">
            <div class="team-row"><span {cs}>{r['Squadra Casa']}</span><span class="team-score-wrapper">{sc_val}</span></div>
            <div class="team-row"><span {os}>{r['Squadra Ospite']}</span><span class="team-score-wrapper">{so_val}</span></div>
        </div>
        <div class="match-footer" onclick="event.stopPropagation()">
            <span class="gym-name">🏟️ {r['Impianto']}</span>
            <div class="action-buttons">{btns_html}</div>
        </div>
    </div>
    """

# ================= SCRAPING =================
_REQUESTS_HEADERS = {
    'User-Agent': 'Mozilla/5.0 (Android 10; Mobile; rv:109.0) Gecko/109.0 Firefox/109.0',
    'Accept-Language': 'it-IT,it;q=0.9',
}
_print_lock = threading.Lock()

def get_match_details_requests(match_url):
    """
    Scarica il dettaglio di una singola gara via requests+BeautifulSoup.
    Thread-safe, non richiede Selenium. Usata nel pool parallelo.
    """
    data_ora_full = "Data da definire"
    data_iso = ""
    luogo = "Impianto non definito"
    link_maps = ""
    parziali_str = ""
    try:
        resp = requests.get(match_url, headers=_REQUESTS_HEADERS, timeout=10)
        resp.raise_for_status()
        soup = BeautifulSoup(resp.text, 'html.parser')
        clean_text = re.sub(r'\s+', ' ', soup.get_text(separator=" ", strip=True).replace('\xa0', ' '))
        date_pattern = re.search(r'(\d{1,2}[/-]\d{1,2}[/-]\d{4}).*?(\d{1,2}[:.:]\d{2})', clean_text)
        if date_pattern:
            d, o = date_pattern.group(1), date_pattern.group(2)
            data_ora_full = f"{d} ⏰ {o}"
            try:
                data_iso = datetime.strptime(d, "%d/%m/%Y").strftime("%Y-%m-%d")
            except Exception:
                pass
        imp = soup.find('div', class_='divImpianto')
        if imp:
            luogo = imp.get_text(strip=True)
        a_map = soup.find('a', href=lambda x: x and ('google.com/maps' in x or 'maps.google' in x))
        if a_map:
            link_maps = a_map['href']
        elif luogo != "Impianto non definito":
            link_maps = "https://www.google.com/maps/search/?api=1&query=" + quote(luogo)
        div_casa = soup.find('div', id='risultatoCasa')
        div_ospite = soup.find('div', id='risultatoOspite')
        if div_casa and div_ospite:
            nums_casa = [el.get_text(strip=True) for el in div_casa.find_all('div', class_='parziale') if re.search(r'\d+', el.get_text())]
            nums_ospite = [el.get_text(strip=True) for el in div_ospite.find_all('div', class_='parziale') if re.search(r'\d+', el.get_text())]
            parziali_str = ",".join([f"{nums_casa[i]}-{nums_ospite[i]}" for i in range(min(len(nums_casa), len(nums_ospite)))])
    except Exception as e:
        with _print_lock:
            logging.debug("Dettaglio non disponibile (%s): %s", match_url, e)
    return data_ora_full, data_iso, luogo, link_maps, parziali_str


def _fetch_match_detail_worker(match_info):
    """Worker per ThreadPoolExecutor: arricchisce un dict-gara con i dettagli."""
    url = match_info.get('_url', '')
    if not url:
        return match_info
    d_ora, d_iso, luogo, maps, parziali = get_match_details_requests(url)
    match_info.update({
        'Data': d_ora,
        'DataISO': d_iso,
        'Impianto': luogo,
        'Maps': maps,
        'Parziali': parziali
    })
    return match_info
def scrape_data():
    """
    Scraping FIPAV con:
    - Cache JSON: salta il dettaglio delle gare già risolte
    - Selenium per le pagine di lista (richiedono JS)
    - ThreadPoolExecutor + requests per i dettagli delle gare (parallelo)
    """
    cache = load_cache()

    chrome_options = Options()
    chrome_options.add_argument("--headless")
    chrome_options.add_argument("--no-sandbox")
    chrome_options.add_argument("--disable-dev-shm-usage")
    driver = webdriver.Chrome(options=chrome_options)
    all_standings, all_avulse = [], []

    # --- Passo 1: raccogli la lista delle gare con Selenium (veloce, solo liste) ---
    pending_detail  = []   # gare senza dati in cache -> da scrapare
    resolved_cached = []   # gare già in cache con dettagli completi

    campionati_to_scrape = {}
    for nome, cid in ALL_CAMPIONATI.items():
        if nome in FINALI_REGIONALI:
            campionati_to_scrape[nome] = FINALI_REGIONALI[nome]
        elif nome in FASI_FINALI:
            campionati_to_scrape[nome] = FASI_FINALI[nome]
        elif nome in PLAY_OUT:
            campionati_to_scrape[nome] = PLAY_OUT[nome]
        else:
            campionati_to_scrape[nome] = cid

    for nome_camp, id_camp in campionati_to_scrape.items():
        if "Serie C" in nome_camp or "Serie D" in nome_camp or nome_camp in FINALI_REGIONALI:
            base_url = "https://www.fipavcampania.it/mobile/"
        else:
            base_url = "https://www.fipavsalerno.it/mobile/"

        logging.info("Scraping lista: %s (id=%s)", nome_camp, id_camp)
        driver.get(f"{base_url}risultati.asp?CampionatoId={id_camp}")
        soup = BeautifulSoup(driver.page_source, 'html.parser')

        curr_giornata = "N/D"
        for el in soup.find_all(['div', 'a']):
            classi = el.get('class', [])
            if el.name == 'div' and 'divGiornata' in classi:
                curr_giornata = el.get_text(strip=True)
            elif el.name == 'a' and 'gara' in classi:
                pt_c = el.find('div', class_='setCasa').get_text(strip=True) if el.find('div', class_='setCasa') else ''
                pt_o = el.find('div', class_='setOspite').get_text(strip=True) if el.find('div', class_='setOspite') else ''
                c = el.find('div', class_='squadraCasa').get_text(strip=True).replace(pt_c, '').strip()
                o = el.find('div', class_='squadraOspite').get_text(strip=True).replace(pt_o, '').strip()

                giornata_label = curr_giornata
                if nome_camp in FINALI_REGIONALI and "Regionali" not in giornata_label:
                    giornata_label = f"\U0001f31f Finali Regionali - {curr_giornata}"
                elif nome_camp in FASI_FINALI and "Fase Finale" not in giornata_label and "Playoff" not in giornata_label:
                    giornata_label = f"\U0001f3c6 Playoff - {curr_giornata}"
                elif nome_camp in PLAY_OUT and "Play" not in giornata_label:
                    giornata_label = f"\U0001f6e1 Play Out - {curr_giornata}"

                match_url = urljoin(base_url, el.get('href', ''))
                cache_key  = _make_cache_key(nome_camp, giornata_label, c, o)
                punteggio  = f"{pt_c}-{pt_o}" if pt_c else ""

                base_record = {
                    '_cache_key': cache_key,
                    '_url': match_url,
                    'Campionato': nome_camp,
                    'Giornata': giornata_label,
                    'Squadra Casa': c,
                    'Squadra Ospite': o,
                    'Punteggio': punteggio,
                    'Set Casa': pt_c,
                    'Set Ospite': pt_o,
                }

                # Usa la cache se: gara gia risolta E dettagli presenti
                cached = cache.get(cache_key)
                if cached and cached.get('Punteggio') and cached.get('DataISO'):
                    full_record = {**base_record, **{
                        'Data':     cached.get('Data', 'Data da definire'),
                        'DataISO':  cached.get('DataISO', ''),
                        'Impianto': cached.get('Impianto', 'Impianto non definito'),
                        'Maps':     cached.get('Maps', ''),
                        'Parziali': cached.get('Parziali', ''),
                    }}
                    resolved_cached.append(full_record)
                else:
                    # Needs live detail fetch
                    pending_detail.append(base_record)

        # Classifica di girone (via Selenium)
        if nome_camp not in FASI_FINALI and nome_camp not in FINALI_REGIONALI:
            try:
                driver.get(f"{base_url}risultati.asp?CampionatoId={id_camp}&vis=classifica")
                tabs = pd.read_html(StringIO(driver.page_source))
                if tabs:
                    df_s = tabs[0]
                    df_s['Campionato'] = nome_camp
                    all_standings.append(df_s)
            except Exception:
                pass

    # Classifiche avulse (via Selenium)
    for nome_camp, id_camp in CAMPIONATI_AVULSI.items():
        if nome_camp in FINALI_REGIONALI or nome_camp in FASI_FINALI or nome_camp in CAMPIONATI_FINITI or nome_camp in PLAY_OUT:
            continue
        try:
            dominio = "fipavcampania.it" if ("Serie" in nome_camp or nome_camp in FINALI_REGIONALI) else "fipavsalerno.it"
            url_avulsa = f"https://www.{dominio}/classifica.aspx?tipo=avulsa&CId={id_camp}"
            driver.get(url_avulsa)
            time.sleep(1)
            tabs = pd.read_html(StringIO(driver.page_source), decimal=',', thousands='.')
            if tabs:
                df_a = max(tabs, key=len)
                df_a = df_a.astype(str)
                df_a.columns = [f"col_{i}" for i in range(len(df_a.columns))]
                df_a['Campionato_Ref'] = nome_camp
                all_avulse.append(df_a)
                logging.info("\u2705 Classifica Avulsa scaricata: %s da %s", nome_camp, dominio)
        except Exception as e:
            logging.warning("\u26a0 Errore scraping avulsa %s: %s", nome_camp, e)

    driver.quit()

    # --- Passo 2: fetch parallelo dei dettagli mancanti ---
    logging.info("Dettagli da scaricare: %d | Da cache: %d", len(pending_detail), len(resolved_cached))
    fetched = []
    if pending_detail:
        with ThreadPoolExecutor(max_workers=SCRAPING_MAX_WORKERS) as pool:
            futures = {pool.submit(_fetch_match_detail_worker, m): m for m in pending_detail}
            done_count = 0
            for future in as_completed(futures):
                done_count += 1
                try:
                    fetched.append(future.result())
                except Exception as exc:
                    fetched.append(futures[future])
                    logging.warning("Worker errore: %s", exc)
                if done_count % 10 == 0:
                    logging.info("  Dettagli: %d/%d completati...", done_count, len(pending_detail))

    all_results = resolved_cached + fetched
    df_ris = pd.DataFrame(all_results)

    df_class  = pd.concat(all_standings, ignore_index=True) if all_standings else pd.DataFrame()
    df_avulse = pd.concat(all_avulse,   ignore_index=True) if all_avulse   else pd.DataFrame()
    return df_ris, df_class, df_avulse
# ================= GENERATORI PAGINE =================
def _render_sponsor_card(sp, card_variant="sponsor-card-partner"):
    nome = html_lib.escape(str(sp.get("nome", "Sponsor")))
    desc = html_lib.escape(str(sp.get("descrizione", "")))
    img_url = str(sp.get("img_url", "")).strip()
    link_url = str(sp.get("link_url", "")).strip() or "#"
    accent = html_lib.escape(str(sp.get("accent_color", "#d32f2f")).strip() or "#d32f2f")
    tier_label = "Main Sponsor" if sp.get("tier") == "main" else "Partner Ufficiale"
    target_attrs = ' target="_blank" rel="noopener noreferrer"' if link_url != "#" else ""

    fallback_html = (
        f'<div class="sponsor-fallback" style="border-top: 3px solid {accent};">'
        f'<div class="sponsor-tier-label" style="color: {accent};">{tier_label}</div>'
        f'<div class="sponsor-name">{nome}</div>'
        + (f'<div class="sponsor-desc">{desc}</div>' if desc else '')
        + '</div>'
    )

    if img_url:
        img_esc = html_lib.escape(img_url)
        inner_html = (
            f'<img src="{img_esc}" alt="{nome}" class="sponsor-img" loading="lazy" '
            f'onerror="this.style.display=\'none\';this.nextElementSibling.style.display=\'flex\';">'
            f'<div class="sponsor-fallback" style="display:none; border-top: 3px solid {accent};">'
            f'<div class="sponsor-tier-label" style="color: {accent};">{tier_label}</div>'
            f'<div class="sponsor-name">{nome}</div>'
            + (f'<div class="sponsor-desc">{desc}</div>' if desc else '')
            + '</div>'
        )
    else:
        inner_html = fallback_html

    return f'<a href="{html_lib.escape(link_url)}"{target_attrs} class="sponsor-card {card_variant}" aria-label="{nome}">{inner_html}</a>'


def genera_sezione_sponsor():
    if not SPONSORS_ENABLED:
        return ""
    attivi = [s for s in SPONSORS_LIST if s.get("active", True)]
    if not attivi:
        return ""

    main_sponsors = [s for s in attivi if s.get("tier") == "main"]
    partner_sponsors = [s for s in attivi if s.get("tier") != "main"]

    cta_html = ""
    if SPONSORS_SHOW_CTA and SPONSORS_CTA_EMAIL:
        cta_html = f'<a href="mailto:{html_lib.escape(SPONSORS_CTA_EMAIL)}?subject=Sponsorizzazione%20Todis%20Pastena%20Volley" class="sponsors-cta-link">Diventa Sponsor</a>'

    header_html = (
        f'<div class="sponsors-header">'
        f'<h2 class="sponsors-title" style="border:none;padding:0;margin:0;">{html_lib.escape(SPONSORS_TITLE)}</h2>'
        f'{cta_html}'
        f'</div>'
    )

    body_html = ""
    if SPONSOR_LAYOUT_MODE == "carousel":
        items = "".join([f'<div class="sponsor-marquee-item">{_render_sponsor_card(sp, "sponsor-card-partner")}</div>' for sp in attivi])
        body_html = f'<div class="sponsor-marquee-wrap"><div class="sponsor-marquee-track">{items}{items}</div></div>'
    elif SPONSOR_LAYOUT_MODE == "strip":
        cards = "".join([_render_sponsor_card(sp, "sponsor-card-main" if sp.get("tier") == "main" else "sponsor-card-partner") for sp in attivi])
        body_html = f'<div class="sponsor-strip">{cards}</div>'
    else:
        for sp in main_sponsors:
            body_html += _render_sponsor_card(sp, "sponsor-card-main")
        if partner_sponsors:
            partners_html = "".join([_render_sponsor_card(sp, "sponsor-card-partner") for sp in partner_sponsors])
            body_html += f'<div class="sponsor-grid">{partners_html}</div>'

    return f'<section class="sponsors-section" aria-label="Sponsor">{header_html}{body_html}</section>'                                                                 
def genera_landing_page(is_frozen=False):
    print(f"📄 Generazione Landing Page...")
    img_scelta = URL_SUNDAY_ALL if is_frozen else URL_SPLIT_IMG
    sponsors_html = genera_sezione_sponsor()
    sponsors_above_choice = sponsors_html if SPONSOR_POSITION == "above_choice" else ""
    sponsors_above_social = sponsors_html if SPONSOR_POSITION != "above_choice" else ""                                                                   
    
    html = f"""<!DOCTYPE html>
    <html lang="it">
    <head>
        <meta charset="UTF-8">
        <meta name="viewport" content="width=device-width, initial-scale=1.0, maximum-scale=1.0, user-scalable=no">
        <meta name="theme-color" content="#d32f2f">
        <title>{NOME_VISUALIZZATO}</title>
        
        <!-- PWA Meta Tags -->
        <meta name="mobile-web-app-capable" content="yes">
        <meta name="apple-mobile-web-app-capable" content="yes">
        <meta name="apple-mobile-web-app-status-bar-style" content="black-translucent">
        <meta name="apple-mobile-web-app-title" content="PastenaVolley">
        
        <link rel="icon" type="image/png" href="{URL_LOGO}">
        <link rel="apple-touch-icon" href="{URL_LOGO}">
        <link rel="manifest" href="manifest.json">
        
        {CSS_BASE}
        {ONESIGNAL_SCRIPT}
    </head>
    <body>
        <div class="app-header">
            <div class="header-left">
                <img src="{URL_LOGO}" alt="Logo" class="logo-main">
                <div><h1>{NOME_VISUALIZZATO}</h1></div>
            </div>
            <div class="nav-buttons">
                <a href="{FILE_SCORE}" title="Segnapunti"><img src="{BTN_SCOREBOARD}" class="nav-icon-img"></a>
            </div>
        </div>
        
        <div class="landing-container">
            {sponsors_above_choice}                  
            <div class="instruction-text">Seleziona la sezione:</div>
            
            <div class="choice-card">
                <img src="{img_scelta}" alt="Scelta Sezione" class="choice-img">
                <div class="click-overlay">
                    <a href="{FILE_MEDIA}" class="click-area" title="Galleria Media"></a>
                    <a href="{FILE_FEMALE}" class="click-area" title="Campionati"></a>
                </div>
            </div>

            {sponsors_above_social}    
            <div class="social-section">
                <div class="social-icons">
                    <a href="https://www.facebook.com/111542261731361?ref=_xav_ig_profile_page_web" target="_blank">
                        <img src="https://upload.wikimedia.org/wikipedia/commons/b/b8/2021_Facebook_icon.svg" class="social-icon-img" alt="Facebook">
                    </a>
                    <a href="https://www.instagram.com/asdcspastena_volley/" target="_blank">
                        <img src="https://upload.wikimedia.org/wikipedia/commons/e/e7/Instagram_logo_2016.svg" class="social-icon-img" alt="Instagram">
                    </a>
                </div>
            </div>
            
            <div class="disclaimer-box">
                <b>Disclaimer:</b> Questa Web App non è ufficiale e non intende sostituirsi ai portali FIPAV. È uno strumento gratuito creato per facilitare la consultazione dei dati delle squadre della ASD CS Pastena. Tutti i dati mostrati sono di pubblico dominio; nessun dato personale, sensibile o riservato viene prelevato.
            </div>
        </div>
        
        <div class="footer-counter">
            <img src="{URL_COUNTER}" alt="Visite"><br>
            <span class="version-text">{APP_VERSION}</span>
            <div class="footer-msg">{FOOTER_MSG}</div>
        </div>
        {INSTALL_POPUPS_HTML}
    </body>
    </html>"""
    with open(FILE_LANDING, "w", encoding="utf-8") as f: 
        f.write(html)

def genera_pagina_media():
    print(f"📸 Generazione Pagina Media Dinamica...")
    
    tutti_i_campionati_media = list(ALL_CAMPIONATI.keys())
    for k in GALLERIA_MEDIA.keys():
        if k not in tutti_i_campionati_media:
            tutti_i_campionati_media.append(k)
            
    media_html = ""
    if not tutti_i_campionati_media:
        media_html = '<div class="empty-media">Nessun contenuto multimediale ancora inserito. In attesa di nuovi caricamenti... 📸</div>'
    else:
        for camp in tutti_i_campionati_media:
            media_list = GALLERIA_MEDIA.get(camp, [])
            
            if camp not in ALL_CAMPIONATI and not media_list:
                continue
                
            camp_label = camp.split(" S.")[0]
            if camp in CAMPIONATI_FINITI:
                icon = "🏁"
                bg_color = "linear-gradient(135deg, #607d8b 0%, #37474f 100%)"
            elif camp in CAMPIONATI_SPECIALI:
                spec = CAMPIONATI_SPECIALI[camp]
                icon = spec.get("badge", "🌟")
                bg_color = spec.get("banner_style", "background: linear-gradient(135deg, #0277bd 0%, #00acc1 100%);").replace("background:", "").rstrip(";").strip()
            elif camp in FINALI_REGIONALI:
                icon = "🌟"
                bg_color = "linear-gradient(135deg, #4a148c 0%, #7b1fa2 100%)"
            elif camp in FASI_FINALI:
                icon = "🏆"
                bg_color = "linear-gradient(135deg, #d32f2f 0%, #ff5252 100%)"
            elif camp in PLAY_OUT:
                icon = "🛡️"
                bg_color = "linear-gradient(135deg, #e65100 0%, #ff9800 100%)"
            else:
                icon = "🏐"
                bg_color = "linear-gradient(135deg, #1976D2 0%, #42A5F5 100%)"
                
            media_html += f'<div class="media-section-title" style="background: {bg_color};">{icon} {camp_label} {icon}</div>'
            
            if not media_list:
                media_html += '<div class="empty-media">Nessun contenuto multimediale ancora inserito per questa squadra. 📸</div>'
            else:
                media_html += '<div class="media-grid">'
                for m in media_list:
                    caption = m.get("caption", "")
                    m_type = m.get("type", "image")
                    url = m.get("url", "")
                    
                    media_html += '<div class="media-card">'
                    if m_type == "video":
                        media_html += f'<div class="video-wrapper"><iframe src="{url}" allowfullscreen></iframe></div>'
                    elif m_type == "instagram":
                        if not url.endswith('/'): url += '/'
                        embed_url = url + "embed/"
                        media_html += f'<div class="ig-wrapper"><iframe src="{embed_url}" frameborder="0" scrolling="no" allowtransparency="true"></iframe></div>'
                    else:
                        media_html += f'<div class="img-wrapper"><img src="{url}" alt="{caption}" loading="lazy"></div>'
                    media_html += f'<div class="media-caption">{caption}</div></div>'
                
                media_html += '</div>'

    html = f"""<!DOCTYPE html>
    <html lang="it">
    <head>
        <meta charset="UTF-8">
        <meta name="viewport" content="width=device-width, initial-scale=1.0, maximum-scale=1.0, user-scalable=no">
        <meta name="theme-color" content="#d32f2f">
        <title>Galleria Media - {NOME_VISUALIZZATO}</title>
        <link rel="icon" type="image/png" href="{URL_LOGO}">
        {CSS_BASE}
        {ONESIGNAL_SCRIPT}
    </head>
    <body>
        <div class="app-header">
            <div class="header-left" onclick="window.location.href='{FILE_LANDING}'">
                <img src="{URL_LOGO}" alt="Logo" class="logo-main">
                <div><h1>Galleria Media</h1><div class="last-update">Torna alla Home</div></div>
            </div>
            <div class="nav-buttons">
                <a href="{FILE_SCORE}" title="Segnapunti"><img src="{BTN_SCOREBOARD}" class="nav-icon-img"></a>
            </div>
        </div>
        
        <div style="flex: 1 1 auto; overflow-y: auto; min-height: 0; -webkit-overflow-scrolling: touch; width: 100%; background-color: #f0f2f5;">
            <div style="padding: 15px; text-align: center;">
                <p style="font-size: 13px; color: #555; margin: 0;">Benvenuti nella sezione Media! Scorri verso il basso per vedere i momenti più belli della stagione.</p>
            </div>

            {media_html}
            
        </div>

        <div class="footer-counter">
            <span class="version-text">{APP_VERSION}</span>
            <div class="footer-msg">{FOOTER_MSG}</div>
        </div>
        {INSTALL_POPUPS_HTML}
    </body>
    </html>"""
    with open(FILE_MEDIA, "w", encoding="utf-8") as f: 
        f.write(html)

def genera_pagina_app(df_ris, df_class, df_avulse, filename, campionati_target, mode="APP"):
    if not campionati_target: return
    
    page_title = "Campionati"
    origin = "maschile" if "maschile" in filename else "femminile"
    
    nav_links = f'<a href="#" onclick="openModal(); return false;"><span id="btn-calendar" class="calendar-container"><img src="{BTN_CALENDAR_EVENTS}" class="nav-icon-img"></span></a><a href="{"generale_m.html" if origin=="maschile" else "generale_f.html"}?from={origin}"><img src="{BTN_ALL_RESULTS}" class="nav-icon-img"></a><a href="{FILE_SCORE}"><img src="{BTN_SCOREBOARD}" class="nav-icon-img"></a>'

    html = f'<!DOCTYPE html><html lang="it"><head><meta charset="UTF-8"><meta name="viewport" content="width=device-width, initial-scale=1.0"><title>{page_title}</title>{CSS_BASE}{ONESIGNAL_SCRIPT}</head><body>'
    html += f'<div id="modal-overlay" class="modal-overlay" onclick="closeModal()"><div class="modal-content" onclick="event.stopPropagation()"><div class="modal-header"><div class="modal-title">📅 Prossimi Appuntamenti</div><button class="close-btn" onclick="closeModal()">×</button></div><div id="modal-body"></div></div></div>'
    html += f'<div class="app-header"><div class="header-left" onclick="window.location.href=\'index.html\'"><img src="{URL_LOGO}" class="logo-main"><div><h1>{page_title}</h1><div class="last-update">{time.strftime("%d/%m %H:%M")}</div></div></div><div class="nav-buttons">{nav_links}</div></div>'

    valid_camps = []
    if not df_class.empty and 'Campionato' in df_class.columns: valid_camps.extend(df_class['Campionato'].unique())
    if not df_ris.empty and 'Campionato' in df_ris.columns: valid_camps.extend(df_ris['Campionato'].unique())
    campionati_disp = [c for c in campionati_target.keys() if c in valid_camps]

    if campionati_disp:
        html += '<div class="tab-bar">'
        for i, camp in enumerate(campionati_disp): 
            tab_label, is_special = _get_camp_tab_label(camp)
            special_cls = " tab-special" if is_special else ""
            html += f'<button id="btn-{i}" class="tab-btn{special_cls} {"active" if i==0 else ""}" onclick="openTab({i})">{tab_label}</button>'
        html += '</div>'

    for i, camp in enumerate(campionati_disp):
        html += f'<div id="content-{i}" class="tab-content {"active" if i==0 else ""}">'
        html += _render_camp_banner(camp, origin=origin)

        if camp not in FASI_FINALI and camp not in FINALI_REGIONALI and not df_class.empty and 'Campionato' in df_class.columns:
            df_c = df_class[df_class['Campionato'] == camp]
            if 'P.' in df_c.columns:
                df_c = df_c.sort_values(by='P.')
            if not df_c.empty:
                if camp in CAMPIONATI_FINITI: html += f"<h2>🏆 Classifica Definitiva</h2>"
                elif camp in PLAY_OUT: html += f"<h2>🛡️ Classifica Play Out</h2>"
                else: html += f"<h2>🏆 Classifica Girone</h2>"
                
                html += '<div class="table-card"><div class="table-scroll"><table><thead><tr><th>Pos</th><th>Squadra</th><th>Pt</th><th>G</th><th>V</th><th>P</th><th>SF</th><th>SS</th></tr></thead><tbody>'
                for _, r in df_c.iterrows():
                    cls = 'class="my-team-row"' if is_target_team(r.get('Squadra'), camp) else ''
                    html += f"<tr {cls}><td>{r.get('P.','-')}</td><td>{r.get('Squadra','?')}</td><td><b>{r.get('Pu.',0)}</b></td><td>{r.get('G.G.',0)}</td><td>{r.get('G.V.',0)}</td><td>{r.get('G.P.',0)}</td><td>{r.get('S.F.',0)}</td><td>{r.get('S.S.',0)}</td></tr>"
                html += '</tbody></table></div></div>'

        if camp not in FASI_FINALI and camp not in PLAY_OUT and camp not in CAMPIONATI_FINITI and not df_avulse.empty and camp in df_avulse['Campionato_Ref'].unique():
            html += f"<h2 style='color: #1565c0; border-left-color: #1565c0;'>🏅 Classifica Generale</h2>"
            df_a = df_avulse[df_avulse['Campionato_Ref'] == camp]
            html += '<div class="table-card" style="border: 1px solid #bbdefb;"><div class="table-scroll"><table><thead><tr style="background-color: #e3f2fd; color: #1565c0;"><th>Pos</th><th>Squadra</th><th>Pz.</th><th>P/G</th><th>Pt</th><th>G</th><th>V</th><th>P</th><th>SF</th><th>SS</th></tr></thead><tbody>'
            for _, r in df_a.iterrows():
                squadra_nome = str(r['col_1'])
                cls = 'class="my-team-row"' if is_target_team(squadra_nome, camp) else ''
                def format_dec(val):
                    val = str(val).replace('nan', '-').strip()
                    if val.endswith('.0'): val = val[:-2]
                    return val.replace('.', ',')
                html += f"<tr {cls}><td>{r['col_0']}</td><td>{squadra_nome}</td><td>{r['col_2']}</td><td>{format_dec(r['col_3'])}</td><td><b>{r['col_4']}</b></td><td>{r['col_5']}</td><td>{r['col_6']}</td><td>{r['col_7']}</td><td>{r['col_8']}</td><td>{r['col_9']}</td></tr>"
            html += '</tbody></table></div></div>'
        
        if camp in CAMPIONATI_FINITI: html += f"<h2>📚 Archivio Calendario</h2>"
        elif camp in FINALI_REGIONALI: html += f"<h2>🌟 Calendario Regionali</h2>"
        elif camp in FASI_FINALI: html += f"<h2>🏆 Calendario Finali</h2>"
        elif camp in PLAY_OUT: html += f"<h2>🛡️ Calendario Play Out</h2>"
        else: html += f"<h2>📅 Calendario Gare</h2>"
        
        html += f'<div class="calendar-controls"><button class="btn-tool" id="btn-sort-{i}" data-sorted="false" onclick="toggleSort({i})">📅 Ordina per Data</button><button class="btn-tool" onclick="printCalendar()">🖨️ Stampa</button></div>'
        html += f'<div id="calendar-container-{i}">'
        if not df_ris.empty and 'Campionato' in df_ris.columns:
            df_todis = df_ris[(df_ris['Campionato'] == camp) & (df_ris['Squadra Casa'].apply(lambda x: is_target_team(x, camp)) | df_ris['Squadra Ospite'].apply(lambda x: is_target_team(x, camp)))]
            for _, r in df_todis.iterrows(): html += crea_card_html(r, camp, is_focus_mode=True)
        html += '</div></div>'

    html += f'<div class="footer-counter"><img src="{URL_COUNTER}"><br><span class="version-text">{APP_VERSION}</span></div>'
    html += INSTALL_POPUPS_HTML
    html += '</body></html>'
    with open(filename, "w", encoding="utf-8") as f: f.write(html)

def genera_pagina_generale(df_ris, df_class, filename, campionati_target, back_link):
    nav_links = f'<a href="#" onclick="openModal(); return false;"><span id="btn-calendar" class="calendar-container"><img src="{BTN_CALENDAR_EVENTS}" class="nav-icon-img"></span></a><a href="#" onclick="tornaAlSettore(); return false;"><img src="{BTN_TODIS_RESULTS}" class="nav-icon-img"></a><a href="{FILE_SCORE}"><img src="{BTN_SCOREBOARD}" class="nav-icon-img"></a>'
    html = f'<!DOCTYPE html><html lang="it"><head><meta charset="UTF-8"><meta name="viewport" content="width=device-width, initial-scale=1.0"><title>Risultati Completi</title>{CSS_BASE}{ONESIGNAL_SCRIPT}</head><body>'
    html += f'<div id="modal-overlay" class="modal-overlay" onclick="closeModal()"><div class="modal-content" onclick="event.stopPropagation()"><div class="modal-header"><div class="modal-title">📅 Prossimi Appuntamenti</div><button class="close-btn" onclick="closeModal()">×</button></div><div id="modal-body"></div></div></div>'
    html += f'<div class="app-header" style="background:#1976D2"><div class="header-left" onclick="window.location.href=\'index.html\'"><img src="{URL_LOGO}" class="logo-main"><h1>Risultati Completi</h1></div><div class="nav-buttons">{nav_links}</div></div>'
    
    valid_camps =[]
    if not df_class.empty and 'Campionato' in df_class.columns: valid_camps.extend(df_class['Campionato'].unique())
    if not df_ris.empty and 'Campionato' in df_ris.columns: valid_camps.extend(df_ris['Campionato'].unique())
    campionati_disp =[c for c in campionati_target.keys() if c in valid_camps]

    html += '<div class="tab-bar">'
    for i, camp in enumerate(campionati_disp): 
        tab_label, is_special = _get_camp_tab_label(camp)
        special_cls = " tab-special" if is_special else ""
        html += f'<button id="btn-{i}" class="tab-btn{special_cls} {"active" if i==0 else ""}" onclick="openTab({i})">{tab_label}</button>'
    html += '</div>'

    origin_gen = "maschile" if "generale_m" in filename else "femminile"
    for i, camp in enumerate(campionati_disp):
        html += f'<div id="content-{i}" class="tab-content {"active" if i==0 else ""}">'
        html += _render_camp_banner(camp, origin=origin_gen)

        # Classifica non inserita se Fasi Finali
        if camp not in FASI_FINALI and camp not in FINALI_REGIONALI and not df_class.empty and 'Campionato' in df_class.columns:
            df_c = df_class[df_class['Campionato'] == camp]
            if 'P.' in df_c.columns:
                df_c = df_c.sort_values(by='P.')
            if not df_c.empty:
                if camp in CAMPIONATI_FINITI: html += f'<h2>🏆 Classifica Definitiva</h2>'
                elif camp in PLAY_OUT: html += f'<h2>🛡️ Classifica Play Out</h2>'
                else: html += f'<h2>🏆 Classifica</h2>'
                
                html += '<div class="table-card"><div class="table-scroll"><table><thead><tr><th>Pos</th><th>Squadra</th><th>Pt</th><th>G</th><th>V</th><th>P</th><th>SF</th><th>SS</th></tr></thead><tbody>'
                for _, r in df_c.iterrows():
                    cls = 'class="my-team-row"' if is_target_team(r.get('Squadra'), camp) else ''
                    html += f"<tr {cls}><td>{r.get('P.','-')}</td><td>{r.get('Squadra','?')}</td><td><b>{r.get('Pu.',0)}</b></td><td>{r.get('G.G.',0)}</td><td>{r.get('G.V.',0)}</td><td>{r.get('G.P.',0)}</td><td>{r.get('S.F.',0)}</td><td>{r.get('S.S.',0)}</td></tr>"
                html += '</tbody></table></div></div>'
        
        if camp in CAMPIONATI_FINITI: html += f'<h2>📚 Archivio Calendario</h2>'
        elif camp in FINALI_REGIONALI: html += f'<h2>🌟 Calendario Finali Regionali</h2>'
        elif camp in FASI_FINALI: html += f'<h2>🏆 Calendario Fasi Finali</h2>'
        elif camp in PLAY_OUT: html += f'<h2>🛡️ Calendario Play Out</h2>'
        else: html += f'<h2>📅 Calendario</h2>'

        html += f'<div class="calendar-controls"><button class="btn-tool" id="btn-sort-{i}" data-sorted="false" onclick="toggleSort({i})">📅 Ordina per Data</button><button class="btn-tool" onclick="printCalendar()">🖨️ Stampa</button></div>'
        html += f'<div id="calendar-container-{i}">'
        if not df_ris.empty and 'Campionato' in df_ris.columns:
            df_r = df_ris[df_ris['Campionato'] == camp]
            for g in df_r['Giornata'].unique():
                html += f'<h3 style="background:#eee; padding:5px; border-radius:4px; margin:10px 0;">{g}</h3>'
                for _, r in df_r[df_r['Giornata'] == g].iterrows(): html += crea_card_html(r, camp, is_focus_mode=False)
        html += '</div></div>'

    html += f'<div class="footer-counter"><img src="{URL_COUNTER}"><br><span class="version-text">{APP_VERSION}</span></div>'
    html += INSTALL_POPUPS_HTML
    html += '</body></html>'
    with open(filename, "w", encoding="utf-8") as f: f.write(html)

def genera_segnapunti():
    html = f'<!DOCTYPE html><html lang="it"><head><meta charset="UTF-8"><meta name="viewport" content="width=device-width, initial-scale=1.0"><title>Segnapunti</title>{SCOREBOARD_CODE}</head></html>'
    with open(FILE_SCORE, "w", encoding="utf-8") as f: f.write(html)

if __name__ == "__main__":
    is_frozen = False
    if ALL_CAMPIONATI:
        is_frozen = all(camp in CAMPIONATI_FINITI for camp in ALL_CAMPIONATI)

    df_ris = pd.DataFrame()

    if is_frozen and ALL_CAMPIONATI:
        logging.info("FREEZE MODE: tutti i campionati sono terminati.")
        genera_landing_page(is_frozen=True)
        genera_pagina_media()
        genera_segnapunti()
    else:
        # Carica la cache PRIMA dello scraping per il confronto risultati nuovi
        cache_precedente = load_cache()

        df_ris, df_class, df_avulse = scrape_data()

        # Salva la cache aggiornata su disco
        save_cache(df_ris)

        genera_landing_page(is_frozen=False)
        genera_pagina_media()

        camp_maschili = {
            **CAMPIONATI_MASCHILI,
            **{k: v["id"] for k, v in CAMPIONATI_SPECIALI.items() if v.get("settore") == "maschile"},
        }
        camp_femminili = {
            **CAMPIONATI_FEMMINILI,
            **{k: v["id"] for k, v in CAMPIONATI_SPECIALI.items() if v.get("settore", "femminile") == "femminile"},
        }

        if camp_maschili:
            genera_pagina_app(df_ris, df_class, df_avulse, FILE_MALE, camp_maschili)
            genera_pagina_generale(df_ris, df_class, FILE_GEN_MALE, camp_maschili, FILE_MALE)

        if camp_femminili:
            genera_pagina_app(df_ris, df_class, df_avulse, FILE_FEMALE, camp_femminili)
            genera_pagina_generale(df_ris, df_class, FILE_GEN_FEMALE, camp_femminili, FILE_FEMALE)

        genera_segnapunti()

        # ---- NOTIFICA 1: Nuovi risultati appena pubblicati ----
        nuovi_risultati = find_new_results(df_ris, cache_precedente)
        for row in nuovi_risultati:
            camp = row['Campionato']
            sc, so = row.get('Set Casa', '?'), row.get('Set Ospite', '?')
            casa, ospite = row['Squadra Casa'], row['Squadra Ospite']
            if camp in CAMPIONATI_SPECIALI:
                label = CAMPIONATI_SPECIALI[camp].get("push_label", camp)
                push_title = f"{label} — Risultato Disponibile!"
                push_msg = f"{camp}: {casa} {sc} - {so} {ospite}"
            else:
                camp_corto = camp.split(" S.")[0]
                push_title = "\U0001f3d0 Risultato Disponibile!"
                push_msg = f"{camp_corto}: {casa} {sc} - {so} {ospite}"
            send_push_notification(push_title, push_msg)
            logging.info("Push 'nuovo risultato' inviata: %s", push_msg)

    # ---- NOTIFICA 2: Giorno della partita ----
    if not df_ris.empty:
        today_iso = datetime.today().strftime('%Y-%m-%d')
        tracking_file = "notified_dates.txt"

        notified_dates = []
        if os.path.exists(tracking_file):
            with open(tracking_file, 'r') as f:
                notified_dates = f.read().splitlines()

        if today_iso not in notified_dates:
            match_oggi = df_ris[df_ris['DataISO'] == today_iso]
            my_match_oggi = match_oggi[match_oggi.apply(_is_notifiable_match, axis=1)] if not match_oggi.empty else match_oggi

            if not my_match_oggi.empty:
                message_lines = []
                only_special = all(m['Campionato'] in CAMPIONATI_SPECIALI for _, m in my_match_oggi.iterrows())
                for _, m in my_match_oggi.iterrows():
                    camp = m['Campionato']
                    if camp in CAMPIONATI_SPECIALI:
                        camp_corto = CAMPIONATI_SPECIALI[camp].get("push_label", camp)
                    else:
                        camp_corto = camp.split(" S.")[0]
                    message_lines.append(f"{camp_corto}: {m['Squadra Casa']} vs {m['Squadra Ospite']}")

                push_title = "\U0001f31f CT Salerno in campo oggi!" if only_special else "\U0001f3d0 E' il giorno della partita!"
                push_msg   = " | ".join(message_lines)
                send_push_notification(push_title, push_msg)

                with open(tracking_file, 'a') as f:
                    f.write(f"{today_iso}\n")
                logging.info("Push 'giorno partita' inviata: %s", push_msg)

    logging.info("\u2705 Generazione %s completata!", APP_VERSION)

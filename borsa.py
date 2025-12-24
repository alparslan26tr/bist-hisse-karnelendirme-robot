import streamlit as st
import yfinance as yf
import pandas as pd
import concurrent.futures

# --- SAYFA AYARLARI ---
st.set_page_config(
    page_title="BIST Borsa Robotu",
    page_icon="📈",
    layout="wide",
    initial_sidebar_state="expanded"
)

# --- ARAYÜZ TEMİZLİĞİ (Deploy Butonunu Gizle) ---
# Bu kod bloğu, sağ üstteki 'Deploy' butonunu CSS ile gizler.
st.markdown(
    """
    <style>
    .stDeployButton {
        visibility: hidden;
    }
    /* Eğer üstteki renkli şeridi ve menüyü tamamen gizlemek isterseniz yorumu kaldırın: */
    /* header {visibility: hidden;} */
    
    /* Eğer 'Made with Streamlit' yazısını gizlemek isterseniz yorumu kaldırın: */
    /* footer {visibility: hidden;} */
    </style>
    """,
    unsafe_allow_html=True
)

# --- BAŞLANGIÇ LİSTESİ (BIST 100 Hisseleri) ---
# BIST 30 hisseleri de bu listenin içindedir.
DEFAULT_HISSELER = [
    'AEFES.IS', 'AGHOL.IS', 'AHGAZ.IS', 'AKBNK.IS', 'AKCNS.IS', 'AKFGY.IS', 'AKFYE.IS', 'AKSA.IS', 'AKSEN.IS', 'ALARK.IS',
    'ALBRK.IS', 'ALFAS.IS', 'ARCLK.IS', 'ASELS.IS', 'ASTOR.IS', 'ASUZU.IS', 'AYDEM.IS', 'BAGFS.IS', 'BERA.IS', 'BIMAS.IS',
    'BIOEN.IS', 'BRSAN.IS', 'BRYAT.IS', 'BUCIM.IS', 'CANTE.IS', 'CCOLA.IS', 'CEMTS.IS', 'CIMSA.IS', 'CWENE.IS', 'DOAS.IS',
    'DOHOL.IS', 'ECILC.IS', 'ECZYT.IS', 'EGEEN.IS', 'EKGYO.IS', 'ENJSA.IS', 'ENKAI.IS', 'EREGL.IS', 'EUPWR.IS', 'EUREN.IS',
    'FROTO.IS', 'GARAN.IS', 'GENIL.IS', 'GESAN.IS', 'GLYHO.IS', 'GSDHO.IS', 'GUBRF.IS', 'GWIND.IS', 'HALKB.IS', 'HEKTS.IS',
    'IMASM.IS', 'IPEKE.IS', 'ISCTR.IS', 'ISDMR.IS', 'ISFIN.IS', 'ISGYO.IS', 'ISMEN.IS', 'IZMDC.IS', 'KARSN.IS', 'KAYSE.IS',
    'KCAER.IS', 'KCHOL.IS', 'KMPUR.IS', 'KONTR.IS', 'KONYA.IS', 'KORDS.IS', 'KOZAA.IS', 'KOZAL.IS', 'KRDMD.IS', 'KZBGY.IS',
    'MAVI.IS', 'MGROS.IS', 'MIATK.IS', 'ODAS.IS', 'OTKAR.IS', 'OYAKC.IS', 'PENTA.IS', 'PETKM.IS', 'PGSUS.IS', 'PSGYO.IS',
    'QUAGR.IS', 'SAHOL.IS', 'SASA.IS', 'SELEC.IS', 'SISE.IS', 'SKBNK.IS', 'SMRTG.IS', 'SNGYO.IS', 'SOKM.IS', 'TAVHL.IS',
    'TCELL.IS', 'THYAO.IS', 'TKFEN.IS', 'TOASO.IS', 'TSKB.IS', 'TTKOM.IS', 'TTRAK.IS', 'TUKAS.IS', 'TUPRS.IS', 'TURSG.IS',
    'ULKER.IS', 'VAKBN.IS', 'VESBE.IS', 'VESTL.IS', 'YEOTK.IS', 'YKBNK.IS', 'YYLGD.IS', 'ZOREN.IS'
]

# --- SESSION STATE (Hisse Listesini Hafızada Tutma) ---
if 'takip_listesi' not in st.session_state:
    st.session_state['takip_listesi'] = DEFAULT_HISSELER

# --- TEKNİK ANALİZ FONKSİYONLARI ---
def rsi_hesapla(series, period=14):
    delta = series.diff(1)
    gain = delta.where(delta > 0, 0)
    loss = -delta.where(delta < 0, 0)
    avg_gain = gain.rolling(window=period).mean()
    avg_loss = loss.rolling(window=period).mean()
    rs = avg_gain / avg_loss
    return 100 - (100 / (1 + rs))

def macd_hesapla(series):
    exp1 = series.ewm(span=12, adjust=False).mean()
    exp2 = series.ewm(span=26, adjust=False).mean()
    macd = exp1 - exp2
    signal = macd.ewm(span=9, adjust=False).mean()
    return macd, signal

def bollinger_hesapla(series, window=20):
    sma = series.rolling(window=window).mean()
    std = series.rolling(window=window).std()
    upper_bb = sma + (2 * std)
    lower_bb = sma - (2 * std)
    return upper_bb, lower_bb

# --- VERİ ÇEKME VE ANALİZ ---
# Tek bir hisseyi analiz eden yardımcı fonksiyon (Paralel işlem için ayrıldı)
def tek_hisse_analiz(sembol):
    try:
        hisse = yf.Ticker(sembol)
        # Son 1 yıllık veri
        df = hisse.history(period="1y")
        
        if df.empty:
            return None

        # --- GÖSTERGE HESAPLAMALARI ---
        current_price = df['Close'].iloc[-1]
        previous_price = df['Close'].iloc[-2]
        
        ema_slow = df['Close'].ewm(span=22, adjust=False).mean().iloc[-1]
        ema_fast = df['Close'].ewm(span=8, adjust=False).mean().iloc[-1]
        
        rsi_series = rsi_hesapla(df['Close'])
        rsi = rsi_series.iloc[-1]
        
        macd_line, signal_line = macd_hesapla(df['Close'])
        macd = macd_line.iloc[-1]
        macd_signal = signal_line.iloc[-1]
        
        upper_bb, lower_bb = bollinger_hesapla(df['Close'])
        bollinger_alt = lower_bb.iloc[-1]
        
        current_volume = df['Volume'].iloc[-1]
        avg_volume = df['Volume'].rolling(window=5).mean().iloc[-1]

        # --- PUANLAMA MOTORU ---
        puan = 0
        detaylar = []
        
        # 1. TREND (40 Puan)
        if current_price > ema_slow:
            puan += 20
            detaylar.append({"kural": "Fiyat > EMA 22 (Trend)", "puan": 20, "durum": True})
        else:
            detaylar.append({"kural": "Fiyat < EMA 22", "puan": 0, "durum": False})
            
        if current_price > ema_fast:
            puan += 10
            detaylar.append({"kural": "Fiyat > EMA 8 (Hız)", "puan": 10, "durum": True})
        else:
            detaylar.append({"kural": "Fiyat < EMA 8", "puan": 0, "durum": False})
            
        if ema_fast > ema_slow:
            puan += 10
            detaylar.append({"kural": "EMA 8 > EMA 22", "puan": 10, "durum": True})
        else:
            detaylar.append({"kural": "EMA 8 < EMA 22", "puan": 0, "durum": False})
        
        # 2. MOMENTUM (30 Puan)
        if 40 <= rsi <= 65:
            puan += 15
            detaylar.append({"kural": "RSI Uygun (40-65)", "puan": 15, "durum": True})
        elif rsi > 70:
            puan -= 10
            detaylar.append({"kural": "RSI Pahalı (>70)", "puan": -10, "durum": False})
        else:
            detaylar.append({"kural": "RSI Nötr", "puan": 0, "durum": False})
            
        if macd > macd_signal:
            puan += 15
            detaylar.append({"kural": "MACD > Sinyal (Al)", "puan": 15, "durum": True})
        else:
            detaylar.append({"kural": "MACD < Sinyal", "puan": 0, "durum": False})
        
        # 3. HACİM (20 Puan)
        if current_volume > avg_volume:
            puan += 20
            detaylar.append({"kural": "Hacim > Ort.", "puan": 20, "durum": True})
        elif current_volume == avg_volume:
            puan += 10
            detaylar.append({"kural": "Hacim = Ort.", "puan": 10, "durum": True})
        else:
            detaylar.append({"kural": "Hacim Düşük", "puan": 0, "durum": False})
            
        # 4. VOLATİLİTE (10 Puan)
        bb_fark_yuzde = ((current_price - bollinger_alt) / bollinger_alt) * 100
        if -1 <= bb_fark_yuzde <= 3:
            puan += 10
            detaylar.append({"kural": "Bollinger Alt Bant", "puan": 10, "durum": True})
        else:
            detaylar.append({"kural": "Bollinger Nötr", "puan": 0, "durum": False})
            
        puan = max(0, min(100, puan))

        # ÖNERİ
        if puan >= 80: oneri = "GÜÇLÜ AL"
        elif puan >= 60: oneri = "AL / İZLE"
        elif puan >= 40: oneri = "NÖTR"
        else: oneri = "SAT"

        # Son 1 haftalık veri hazırlığı
        df['Degisim'] = df['Close'].pct_change() * 100
        gecmis_veri = df.tail(5)[['Close', 'Degisim', 'Volume']].sort_index(ascending=False)

        return {
            "Sembol": sembol.replace('.IS', ''),
            "Fiyat": round(current_price, 2),
            "Değişim %": round(((current_price - previous_price) / previous_price) * 100, 2),
            "Puan": puan,
            "Öneri": oneri,
            "RSI": round(rsi, 1),
            "MACD": round(macd, 2),
            "Hacim": f"{int(current_volume/1000000)}M",
            "Detaylar": detaylar,
            "GecmisVeri": gecmis_veri
        }
        
    except Exception as e:
        return None

# Not: Fonksiyona hisse listesini parametre olarak gönderiyoruz ki liste değişince cache yenilensin.
@st.cache_data(ttl=60)
def verileri_getir_ve_analiz_et(hisse_listesi):
    sonuclar = []
    
    if not hisse_listesi:
        return pd.DataFrame()
    
    # İlerleme çubuğu
    progress_bar = st.progress(0)
    status_text = st.empty()
    
    # ThreadPoolExecutor ile paralel veri çekme
    with concurrent.futures.ThreadPoolExecutor() as executor:
        # Her hisse için bir görev oluştur
        future_to_hisse = {executor.submit(tek_hisse_analiz, sembol): sembol for sembol in hisse_listesi}
        
        for i, future in enumerate(concurrent.futures.as_completed(future_to_hisse)):
            sembol = future_to_hisse[future]
            status_text.text(f"{sembol} verileri analiz ediliyor... ({i+1}/{len(hisse_listesi)})")
            progress_bar.progress((i + 1) / len(hisse_listesi))
            
            sonuc = future.result()
            if sonuc:
                sonuclar.append(sonuc)
            
    progress_bar.empty()
    status_text.empty()
    
    if not sonuclar:
        return pd.DataFrame()
        
    return pd.DataFrame(sonuclar).sort_values(by="Puan", ascending=False)

# --- ARAYÜZ (FRONTEND) ---
st.title("🤖 Borsa Robotu(Alp Arslan)")

# Yan Menü (Sidebar)
with st.sidebar:
    st.header("⚙️ Kontrol Paneli")
    
    # --- YENİ ÖZELLİK: HİSSE YÖNETİMİ ---
    st.subheader("📋 Hisse Yönetimi")
    
    # 1. HİSSE EKLEME
    with st.expander("➕ Yeni Hisse Ekle"):
        yeni_kod = st.text_input("Hisse Kodu (Örn: ARCLK)").upper()
        if st.button("Listeye Ekle"):
            if yeni_kod:
                # .IS uzantısı kontrolü
                if not yeni_kod.endswith(".IS"):
                    yeni_kod += ".IS"
                
                # Listede var mı kontrolü
                if yeni_kod not in st.session_state['takip_listesi']:
                    st.session_state['takip_listesi'].append(yeni_kod)
                    st.success(f"{yeni_kod} eklendi!")
                    st.rerun() # Sayfayı yenile ki liste güncellensin
                else:
                    st.warning("Bu hisse zaten listenizde var.")
    
    # 2. HİSSE LİSTESİ VE ÇIKARMA
    # Multiselect kullanarak kullanıcıya çıkarma imkanı veriyoruz
    secilen_hisseler = st.multiselect(
        "Analiz Edilecek Hisseler :",
        options=st.session_state['takip_listesi'],
        default=st.session_state['takip_listesi']
    )
    
    st.divider()
    
    if st.button("🔄 Analizi Yenile", use_container_width=True):
        st.cache_data.clear()
        st.rerun()
    
    st.info("ℹ️ Eklediğiniz hisseler bu oturum boyunca korunur. Sayfayı kapatırsanız varsayılan listeye döner.")

# --- ANA EKRAN ---

# Analizi, kullanıcının seçtiği (multiselect'ten gelen) listeye göre yap
if not secilen_hisseler:
    st.warning("⚠️ Lütfen soldaki menüden en az bir hisse seçin.")
else:
    df_sonuc = verileri_getir_ve_analiz_et(secilen_hisseler)

    if not df_sonuc.empty:
        # Özet Metrikler
        col1, col2, col3 ,col4= st.columns(4)
        en_yuksek = df_sonuc.iloc[0]
        with col1:
            st.metric("🏆 Lider Hisse", f"{en_yuksek['Sembol']}", f"{en_yuksek['Puan']} Puan")
        with col2:
            yukselis = df_sonuc[df_sonuc['Öneri'] == 'GÜÇLÜ AL'].shape[0]
            st.metric("🟢 Güçlü Al Sinyali", f"{yukselis} Adet")
        with col4:
            dusus = df_sonuc[df_sonuc['Öneri'] == 'SAT'].shape[0]
            st.metric("🔴 Sat Sinyali", f"{dusus} Adet")
        with col3:
            sabit = df_sonuc[df_sonuc['Öneri'] == 'AL / İZLE'].shape[0]
            st.metric("🔵 Al/İzle Sinyali", f"{sabit} Adet")
            

        

        

        st.divider()

        # Ekranı böl
        col_tablo, col_detay = st.columns([1.5, 1])

        with col_tablo:
            st.subheader("📊 Puan Tablosu")
            
            def renk_ver(val):
                color = 'red'
                if val == 'GÜÇLÜ AL': color = 'green'
                elif val == 'AL / İZLE': color = 'blue'
                elif val == 'NÖTR': color = 'gray'
                return f'color: {color}; font-weight: bold'

            gosterilecek_df = df_sonuc.drop(columns=["Detaylar", "GecmisVeri"])
            st.dataframe(
                gosterilecek_df.style.map(renk_ver, subset=['Öneri'])
                                     .format({"Fiyat": "{:.2f} ₺", "Değişim %": "%{:.2f}", "Puan": "{:.0f}"}),
                use_container_width=True,
                height=600
            )

        with col_detay:
            st.subheader("🔍 Detaylı Karne")
            
            secilen_hisse_detay = st.selectbox("İncelemek için hisse seçin:", df_sonuc['Sembol'].tolist())
            
            if secilen_hisse_detay:
                hisse_data = df_sonuc[df_sonuc['Sembol'] == secilen_hisse_detay].iloc[0]
                detaylar = hisse_data['Detaylar']
                
                score_color = "#ef4444" 
                if hisse_data['Puan'] >= 80: score_color = "#22c55e" 
                elif hisse_data['Puan'] >= 60: score_color = "#3b82f6" 
                elif hisse_data['Puan'] >= 40: score_color = "#6b7280" 
                
                st.markdown(f"""
                <div style="text-align: center; margin-bottom: 20px; padding: 20px; background-color: #1e293b; border-radius: 10px;">
                    <h2 style="color: white; margin:0;">{hisse_data['Sembol']}</h2>
                    <div style="
                        display: inline-flex;
                        justify-content: center;
                        align-items: center;
                        width: 120px;
                        height: 120px;
                        border-radius: 50%;
                        border: 8px solid {score_color};
                        font-size: 40px;
                        font-weight: bold;
                        color: {score_color};
                        margin-top: 15px;
                    ">
                        {hisse_data['Puan']}
                    </div>
                    <h3 style="margin-top: 10px; color: {score_color};">{hisse_data['Öneri']}</h3>
                </div>
                """, unsafe_allow_html=True)
                
                k1, k2 = st.columns(2)
                k1.metric("Fiyat", f"{hisse_data['Fiyat']} ₺", f"%{hisse_data['Değişim %']}")
                k2.metric("RSI (14)", f"{hisse_data['RSI']}")
                
                st.markdown("### 📅 Son 1 Haftalık Hareket")
                gecmis_df = hisse_data['GecmisVeri'].copy()
                # Sütun isimlerini ve formatı düzenle
                gecmis_df.columns = ["Fiyat", "Değişim %", "Hacim"]
                gecmis_df.index.name = "Tarih"
                gecmis_df.index = gecmis_df.index.strftime('%d-%m-%Y')

                st.dataframe(
                    gecmis_df.style.format({
                        "Fiyat": "{:.2f} ₺",
                        "Değişim %": "%{:+.2f}",
                        "Hacim": "{:,.0f}"
                    }),
                    use_container_width=True
                )

                st.markdown("### 📝 Kriter Detayları")
                
                for detay in detaylar:
                    icon = "✅" if detay['durum'] else "❌"
                    if detay['puan'] < 0: icon = "⚠️"
                    
                    puan_text = f"+{detay['puan']}" if detay['puan'] > 0 else f"{detay['puan']}"
                    puan_style = "color: #4ade80;" if detay['puan'] > 0 else "color: #f87171;" if detay['puan'] < 0 else "color: #94a3b8;"
                    if detay['puan'] == 0: puan_text = "0"
                    
                    st.markdown(f"""
                    <div style="
                        display: flex; 
                        justify-content: space-between; 
                        margin-bottom: 8px; 
                        padding: 8px; 
                        background-color: #334155; 
                        border-radius: 6px;
                        align-items: center;">
                        <span style="font-size: 14px; color: #e2e8f0;">{icon} {detay['kural']}</span>
                        <span style="font-weight: bold; font-family: monospace; {puan_style}">{puan_text}</span>
                    </div>
                    """, unsafe_allow_html=True)
    else:
        st.info("Veri alınamadı veya piyasa kapalı olabilir.")
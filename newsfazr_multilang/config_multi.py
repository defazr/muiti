# config_multi.py - 다국어 뉴스 자동화 설정 파일
import os
from dotenv import load_dotenv

# .env 파일 로드
load_dotenv()

# Claude API 설정
CLAUDE_API_KEY = os.getenv("CLAUDE_API_KEY")
if not CLAUDE_API_KEY:
    raise ValueError("CLAUDE_API_KEY 환경 변수가 설정되지 않았습니다. .env 파일을 확인하세요.")

# RapidAPI 공통 설정
RAPIDAPI_KEY = os.getenv("RAPIDAPI_KEY")
if not RAPIDAPI_KEY:
    raise ValueError("RAPIDAPI_KEY 환경 변수가 설정되지 않았습니다. .env 파일을 확인하세요.")

# News API 설정 (RapidAPI)
BONAI_API_HOST = "news-api14.p.rapidapi.com"
BONAI_API_BASE_URL = "https://news-api14.p.rapidapi.com/v2"

# Real-Time News API 설정 (백업용)
REALTIME_API_HOST = "real-time-news-data.p.rapidapi.com"
REALTIME_API_BASE_URL = "https://real-time-news-data.p.rapidapi.com"

# 활성 API 선택 ("bonai" 또는 "realtime")
ACTIVE_API = "bonai"

# 기본 언어 및 국가 설정
DEFAULT_LANGUAGE = "ko"
DEFAULT_COUNTRY = "KR"

# WordPress 공통 설정
WP_USERNAME = os.getenv("WP_USERNAME", "fazr")
WP_APP_PASSWORD = os.getenv("WP_APP_PASSWORD")

if not WP_APP_PASSWORD:
    raise ValueError("WP_APP_PASSWORD 환경 변수가 설정되지 않았습니다. .env 파일을 확인하세요.")

# 국가별 설정 (6개 국가: 한국 + 5개 해외)
COUNTRIES = {
    "kr": {
        "name": "Korea",
        "language": "Korean",
        "language_code": "ko",
        "wordpress_url": os.getenv("WP_URL_KR", "https://news.fazr.co.kr"),
        "csv_url": os.getenv("CSV_URL_KR", "https://docs.google.com/spreadsheets/d/e/2PACX-1vQHbntQ9j0JM6OhHeCgogi-cSy7wyqP4BgbL8qrc6otsTPOv_Sh9vkjeEv3_AUiaDv8wUFGKTG0KYxG/pub?output=csv"),
        "category_id": 16,  # WordPress "뉴스" 카테고리 ID
        "enabled": True,  # 전체 활성화
        "use_coupang": True,  # 한국만 쿠팡 어필리에이트 활성화
        "use_amazon": True,  # 한국도 Amazon 활성화 (Daily Deals 하나만)
        "use_carousel": True,  # 한국만 캐러셀 숏코드 활성화
        "coupang_partner_id": os.getenv("COUPANG_PARTNER_ID", "932002"),
        "coupang_tracking_code": os.getenv("COUPANG_TRACKING_CODE", "AF9676589")
    },
    "us": {
        "name": "USA",
        "language": "English",
        "language_code": "en",
        "wordpress_url": os.getenv("WP_URL_US", "https://us.fazr.co.kr"),
        "csv_url": os.getenv("CSV_URL_US", "https://docs.google.com/spreadsheets/d/e/2PACX-1vRJoE0THmm3uVYcjQSlG4vc563qPvWmgvYS-K5WvP540mx0JYx04-Jfpu5VEVpy82WbUozZlQu-6BdB/pub?output=csv"),
        "category_id": 1,  # WordPress 카테고리 ID
        "enabled": True,  # 전체 활성화
        "use_coupang": False,
        "use_amazon": True,
        "use_carousel": False
    },
    "jp": {
        "name": "Japan",
        "language": "Japanese",
        "language_code": "ja",
        "wordpress_url": os.getenv("WP_URL_JP", "https://jp.fazr.co.kr"),
        "csv_url": os.getenv("CSV_URL_JP", "https://docs.google.com/spreadsheets/d/e/2PACX-1vRJoE0THmm3uVYcjQSlG4vc563qPvWmgvYS-K5WvP540mx0JYx04-Jfpu5VEVpy82WbUozZlQu-6BdB/pub?output=csv"),
        "category_id": 1,
        "enabled": True,  # 전체 활성화
        "use_coupang": False,
        "use_amazon": True,
        "use_carousel": False
    },
    "th": {
        "name": "Thailand",
        "language": "Thai",
        "language_code": "th",
        "wordpress_url": os.getenv("WP_URL_TH", "https://th.fazr.co.kr"),
        "csv_url": os.getenv("CSV_URL_TH", "https://docs.google.com/spreadsheets/d/e/2PACX-1vRJoE0THmm3uVYcjQSlG4vc563qPvWmgvYS-K5WvP540mx0JYx04-Jfpu5VEVpy82WbUozZlQu-6BdB/pub?output=csv"),
        "category_id": 1,
        "enabled": True,  # 전체 테스트 활성화
        "use_coupang": False,
        "use_amazon": True,
        "use_carousel": False
    },
    "id": {
        "name": "Indonesia",
        "language": "Indonesian",
        "language_code": "id",
        "wordpress_url": os.getenv("WP_URL_ID", "https://id.fazr.co.kr"),
        "csv_url": os.getenv("CSV_URL_ID", "https://docs.google.com/spreadsheets/d/e/2PACX-1vRJoE0THmm3uVYcjQSlG4vc563qPvWmgvYS-K5WvP540mx0JYx04-Jfpu5VEVpy82WbUozZlQu-6BdB/pub?output=csv"),
        "category_id": 1,
        "enabled": True,  # 인도네시아 테스트 활성화
        "use_coupang": False,
        "use_amazon": True,
        "use_carousel": False
    },
    "br": {
        "name": "Brazil",
        "language": "Portuguese",
        "language_code": "pt",
        "wordpress_url": os.getenv("WP_URL_BR", "https://br.fazr.co.kr"),
        "csv_url": os.getenv("CSV_URL_BR", "https://docs.google.com/spreadsheets/d/e/2PACX-1vRJoE0THmm3uVYcjQSlG4vc563qPvWmgvYS-K5WvP540mx0JYx04-Jfpu5VEVpy82WbUozZlQu-6BdB/pub?output=csv"),
        "category_id": 1,
        "enabled": True,  # 전체 활성화
        "use_coupang": False,
        "use_amazon": True,
        "use_carousel": False
    }
}

# 기본 사이트 링크 (CSV 로드 실패 시 사용)
DEFAULT_SITE_LINKS = [
    {"name": "Fazr", "url": "https://fazr.co.kr"},
    {"name": "Green News", "url": "https://newsforgreens.com"},
    {"name": "In-Book", "url": "https://in-book.co.kr"}
]

# Amazon 어필리에이트 설정
AMAZON_AFFILIATE_TAG = "kwaveusa-20"  # Amazon Associates Tag ID
AMAZON_AFFILIATE_ENABLED = True  # 어필리에이트 버튼 활성화/비활성화

# 키워드 기반 Amazon 상품 검색 링크 (자동 생성)
AMAZON_SEARCH_KEYWORDS = {
    # K-POP 그룹별
    "bts": "bts+kpop+album+merchandise",
    "blackpink": "blackpink+album+lightstick",
    "twice": "twice+kpop+album",
    "newjeans": "newjeans+kpop+album",
    "aespa": "aespa+kpop+album",
    "seventeen": "seventeen+kpop+album",
    "stray kids": "stray+kids+album",
    "exo": "exo+kpop+album",

    # 카테고리별
    "kpop": "kpop+album+merchandise",
    "drama": "korean+drama+dvd+streaming",
    "kdrama": "korean+drama+dvd",
    "beauty": "korean+skincare+cosmetics",
    "fashion": "korean+fashion+style",
    "food": "korean+food+snacks",

    # 기본 (매칭 안 될 때)
    "default": "korean+kpop+culture"
}

# 처리된 URL 저장 파일 (국가별로 분리)
PROCESSED_URLS_FILE_TEMPLATE = "processed_urls_{country}.json"

# 처리된 URL 최대 보관 개수
MAX_PROCESSED_URLS = 50  # 최근 50개만 유지 (오후/저녁 게시 활성화)

# 로깅 설정
LOG_FILE = "newsfazr_multilang_log.txt"
LOG_LEVEL = "INFO"

# 자동 포스팅 간격 (초)
POSTING_INTERVAL = 30 * 60  # 30분으로 증가 (뉴스 소모량 감소: 48개/일)

# 기본 게시 상태 ("draft" 또는 "publish")
# "draft": 임시글로 저장 (예약 발행 테스트용)
# "publish": 즉시 게시
DEFAULT_POST_STATUS = "draft"

# 뉴스 수집 설정
POSTS_PER_FETCH = 200  # 200개로 감소 (서버 부담 최소화, 페이지당 10개 × 20페이지)

# 뉴스 소스 선택 ("rss", "api", "both")
# "rss": Naver/Daum RSS 크롤링만 사용 (무료, 무제한, 최신 한국 뉴스)
# "api": RapidAPI만 사용 (키워드 기반, 제한적)
# "both": RSS 우선, 실패 시 API로 폴백
NEWS_SOURCE = "rss"  # RSS 크롤링을 주요 소스로 사용

# 한국 K-POP/아이돌/드라마 필터링 키워드
# 외국 연예인 뉴스를 제외하고 한국 관련만 선택
KOREAN_ENTERTAINMENT_KEYWORDS = [
    # K-POP 그룹 (메이저)
    "BTS", "방탄소년단", "블랙핑크", "BLACKPINK", "트와이스", "TWICE",
    "아이브", "IVE", "뉴진스", "NewJeans", "에스파", "aespa",
    "세븐틴", "SEVENTEEN", "엔시티", "NCT", "스트레이키즈", "Stray Kids",
    "르세라핌", "LE SSERAFIM", "아이즈원", "IZ*ONE", "엑소", "EXO",

    # 배우/배우진
    "배우", "출연", "캐스팅", "드라마", "영화", "tvN", "JTBC", "넷플릭스",
    "송혜교", "전지현", "손예진", "이민호", "김수현", "박서준",

    # 일반 키워드
    "K-POP", "케이팝", "아이돌", "걸그룹", "보이그룹", "컴백", "신곡",
    "음악방송", "음악중심", "인기가요", "뮤직뱅크", "엠카운트다운",
    "가요대전", "골든디스크", "서울가요대상", "멜론뮤직어워드",
    "한국", "국내", "소속사", "SM", "YG", "JYP", "하이브", "HYBE",

    # 드라마/예능
    "무한도전", "런닝맨", "나혼자산다", "골목식당", "백종원",
    "유재석", "강호동", "신동엽", "이경규"
]

# 제외할 외국 연예인 키워드 (이 키워드가 있으면 제외) - 비활성화됨
EXCLUDE_FOREIGN_KEYWORDS = [
    # 모든 필터링 비활성화 (사용자 요청)
]

# 제외할 비극적/부정적 뉴스 키워드 (Amazon 버튼 부적절) - 비활성화됨
EXCLUDE_NEGATIVE_KEYWORDS = [
    # 모든 필터링 비활성화 (사용자 요청)
]

# Claude API 설정
CLAUDE_MODEL = "claude-3-5-sonnet-20241022"  # Claude 3.5 Sonnet 또는 "claude-opus-4-20250514"
CLAUDE_MAX_TOKENS = 2000  # 블로그 글 길이
CLAUDE_TEMPERATURE = 0.7  # 창의성 (0.0 ~ 1.0)

# 모델별 글자 수 목표 및 SEO 설정
MODEL_SETTINGS = {
    "claude-3-5-sonnet-20241022": {
        "target_words": "1500-2000 characters",  # 1500-2000자
        "focus_keyword_min": 7  # 포커스 키워드 최소 7-10회 출현
    },
    "claude-opus-4-20250514": {
        "target_words": "2000-2500 characters",  # 2000-2500자
        "focus_keyword_min": 10
    }
}

# 재작성 프롬프트 템플릿 (언어별 번역)
REWRITE_PROMPT_TEMPLATES = {
    "Korean": """당신은 전문 블로그 작가입니다. 다음 뉴스 기사를 SEO 최적화된 고품질 블로그 글로 재작성해주세요.

뉴스 제목: {title}
출처: {publisher}
카테고리: {category}

필수 요구사항:
1. 길이: 1500-2000자 (최소 1500자 필수)
2. HTML 구조: H2, H3 태그로 명확하게 구조화
   - **중요: H2, H3 제목은 반드시 짧고 간결하게 (최대 5-7단어)**
   - 예: "배경과 상황", "주요 반응", "앞으로의 전망"
3. SEO 최적화:
   - 포커스 키워드: "{focus_keyword}"
   - 본문에 포커스 키워드를 7-10회 자연스럽게 삽입
   - 제목에 포커스 키워드 1회 포함
4. 자연스러운 한국어 블로그 스타일
5. 독자의 흥미를 끄는 서론
6. 정보가 풍부한 본문 (H2, H3로 구분)
7. 자연스러운 마무리 (CTA는 불필요)

HTML 구조 예시 (제목은 짧게):
<h2>주요 내용</h2>
<p>내용...</p>
<h3>배경 설명</h3>
<p>내용...</p>
<h3>반응과 논란</h3>
<p>내용...</p>
<h2>향후 전망</h2>
<p>내용...</p>

지금 바로 SEO 최적화된 블로그 글을 HTML 형식으로 작성해주세요 (<html>, <body> 태그 제외, 본문만):""",

    "English": """You are a professional blog writer. Please rewrite the following news article as a high-quality SEO-optimized blog post.

News Title: {title}
Source: {publisher}
Category: {category}

Requirements:
1. Length: 1500-2000 characters (minimum 1500 characters required)
2. HTML Structure: Clearly structured with H2 and H3 tags
   - **IMPORTANT: Keep H2 and H3 headings SHORT and CONCISE (maximum 5-7 words)**
   - Examples: "Background Story", "Public Reaction", "Future Outlook"
3. SEO Optimization:
   - Focus Keyword: "{focus_keyword}"
   - **CRITICAL REQUIREMENT: The very first sentence of your content MUST begin with "{focus_keyword}"**
   - Example: If focus keyword is "boyfriend going", start with: "{focus_keyword} has become a trending topic..." or "{focus_keyword} is making headlines..."
   - Naturally include the focus keyword 7-10 times throughout the content
   - Use the focus keyword in H2 or H3 headings when relevant
4. Natural English blog style
5. Engaging introduction to capture readers' interest
6. Information-rich content (organized with H2, H3 tags)
7. Natural conclusion (no CTA needed)

HTML Structure Example (SHORT headings):
<p>{focus_keyword} has become a trending topic... [engaging first paragraph]</p>
<h2>Main Story</h2>
<p>Content...</p>
<h3>Background Details</h3>
<p>Content...</p>
<h3>Public Response</h3>
<p>Content...</p>
<h2>What's Next</h2>
<p>Content...</p>

REMEMBER: Your very first sentence MUST start with the exact focus keyword "{focus_keyword}".

Please write an SEO-optimized blog post now in HTML format (excluding <html> and <body> tags, content only):""",

    "Japanese": """あなたはプロのブログライターです。以下のニュース記事をSEO最適化された高品質なブログ記事として書き直してください。

ニュースタイトル: {title}
出典: {publisher}
カテゴリ: {category}

必須要件:
1. 文字数: 1500-2000文字（最低1500文字必須）
2. HTML構造: H2、H3タグで明確に構造化
   - **重要: H2、H3の見出しは短く簡潔に（最大5-7語）**
   - 例: 「背景と状況」「主な反応」「今後の展望」
3. SEO最適化:
   - フォーカスキーワード: "{focus_keyword}"
   - **重要: 最初の文は必ず"{focus_keyword}"で始めてください**
   - 例: フォーカスキーワードが「彼氏行く」の場合、「{focus_keyword}がトレンドトピックになっています...」または「{focus_keyword}が話題を集めています...」のように始める
   - 本文にフォーカスキーワードを7-10回自然に挿入
   - H2またはH3の見出しにフォーカスキーワードを含める
4. 自然な日本語ブログスタイル
5. 読者の興味を引く序論
6. 情報豊富な本文（H2、H3で区分）
7. 自然な締めくくり（CTAは不要）

HTML構造例（短い見出し）:
<p>{focus_keyword}がトレンドトピックになっています... [魅力的な最初の段落]</p>
<h2>主な内容</h2>
<p>内容...</p>
<h3>背景説明</h3>
<p>内容...</p>
<h3>反応と論争</h3>
<p>内容...</p>
<h2>今後の展望</h2>
<p>内容...</p>

重要: 最初の文は必ずフォーカスキーワード"{focus_keyword}"で始めてください。

今すぐSEO最適化されたブログ記事をHTML形式で作成してください（<html>、<body>タグを除き、本文のみ）:""",

    "Thai": """คุณเป็นนักเขียนบล็อกมืออาชีพ กรุณาเขียนบทความข่าวต่อไปนี้ใหม่เป็นบทความบล็อกคุณภาพสูงที่ปรับแต่ง SEO

หัวข้อข่าว: {title}
แหล่งที่มา: {publisher}
หมวดหมู่: {category}

ข้อกำหนด:
1. ความยาว: 1500-2000 ตัวอักษร (ต้องมีอย่างน้อย 1500 ตัวอักษร)
2. โครงสร้าง HTML: จัดโครงสร้างอย่างชัดเจนด้วยแท็ก H2 และ H3
   - **สำคัญ: หัวข้อ H2 และ H3 ต้องสั้นและกระชับ (ไม่เกิน 5-7 คำ)**
   - ตัวอย่าง: "เบื้องหลังเรื่องราว", "ปฏิกิริยาสาธารณะ", "แนวโน้มอนาคต"
3. การปรับแต่ง SEO:
   - คำหลัก: "{focus_keyword}"
   - **สำคัญมาก: ประโยคแรกของเนื้อหาต้องเริ่มต้นด้วย "{focus_keyword}"**
   - ตัวอย่าง: หากคำหลักคือ "แฟนไป" ให้เริ่มต้นด้วย "{focus_keyword} กลายเป็นหัวข้อที่กำลังมาแรง..." หรือ "{focus_keyword} กำลังสร้างกระแส..."
   - ใส่คำหลักอย่างเป็นธรรมชาติ 7-10 ครั้งในเนื้อหา
   - ใส่คำหลักในหัวข้อ H2 หรือ H3 เมื่อเหมาะสม
4. สไตล์บล็อกภาษาไทยที่เป็นธรรมชาติ
5. บทนำที่ดึงดูดความสนใจของผู้อ่าน
6. เนื้อหาที่อุดมไปด้วยข้อมูล (จัดระเบียบด้วยแท็ก H2, H3)
7. บทสรุปที่เป็นธรรมชาติ (ไม่จำเป็นต้องมี CTA)

ตัวอย่างโครงสร้าง HTML (หัวข้อสั้น):
<p>{focus_keyword} กลายเป็นหัวข้อที่กำลังมาแรง... [ย่อหน้าแรกที่น่าสนใจ]</p>
<h2>เรื่องราวหลัก</h2>
<p>เนื้อหา...</p>
<h3>รายละเอียดเบื้องหลัง</h3>
<p>เนื้อหา...</p>
<h3>การตอบสนอง</h3>
<p>เนื้อหา...</p>
<h2>อนาคต</h2>
<p>เนื้อหา...</p>

จำไว้: ประโยคแรกของคุณต้องเริ่มต้นด้วยคำหลัก "{focus_keyword}"

โปรดเขียนบทความบล็อกที่ปรับแต่ง SEO ในรูปแบบ HTML (ไม่รวมแท็ก <html> และ <body> เฉพาะเนื้อหา):""",

    "Indonesian": """Anda adalah penulis blog profesional. Silakan tulis ulang artikel berita berikut sebagai artikel blog berkualitas tinggi yang dioptimalkan untuk SEO.

Judul Berita: {title}
Sumber: {publisher}
Kategori: {category}

Persyaratan:
1. Panjang: 1500-2000 karakter (minimum 1500 karakter wajib)
2. Struktur HTML: Terstruktur jelas dengan tag H2 dan H3
   - **PENTING: Judul H2 dan H3 harus PENDEK dan RINGKAS (maksimal 5-7 kata)**
   - Contoh: "Latar Belakang", "Reaksi Publik", "Prospek Masa Depan"
3. Optimasi SEO:
   - Kata Kunci Fokus: "{focus_keyword}"
   - **PERSYARATAN KRITIS: Kalimat pertama dari konten Anda HARUS dimulai dengan "{focus_keyword}"**
   - Contoh: Jika kata kunci fokus adalah "pacar pergi", mulai dengan: "{focus_keyword} telah menjadi topik yang sedang tren..." atau "{focus_keyword} sedang menjadi perbincangan..."
   - Masukkan kata kunci fokus secara alami 7-10 kali dalam konten
   - Gunakan kata kunci fokus dalam judul H2 atau H3 bila relevan
4. Gaya blog bahasa Indonesia yang alami
5. Pendahuluan yang menarik minat pembaca
6. Konten yang kaya informasi (diorganisir dengan tag H2, H3)
7. Kesimpulan yang alami (tidak perlu CTA)

Contoh Struktur HTML (judul pendek):
<p>{focus_keyword} telah menjadi topik yang sedang tren... [paragraf pertama yang menarik]</p>
<h2>Cerita Utama</h2>
<p>Konten...</p>
<h3>Detail Latar Belakang</h3>
<p>Konten...</p>
<h3>Tanggapan Publik</h3>
<p>Konten...</p>
<h2>Apa Selanjutnya</h2>
<p>Konten...</p>

INGAT: Kalimat pertama Anda HARUS dimulai dengan kata kunci fokus "{focus_keyword}".

Silakan tulis artikel blog yang dioptimalkan untuk SEO sekarang dalam format HTML (tanpa tag <html> dan <body>, hanya konten):""",

    "Portuguese": """Você é um escritor de blog profissional. Por favor, reescreva o seguinte artigo de notícias como um post de blog de alta qualidade otimizado para SEO.

Título da Notícia: {title}
Fonte: {publisher}
Categoria: {category}

Requisitos:
1. Comprimento: 1500-2000 caracteres (mínimo de 1500 caracteres obrigatório)
2. Estrutura HTML: Claramente estruturado com tags H2 e H3
   - **IMPORTANTE: Títulos H2 e H3 devem ser CURTOS e CONCISOS (máximo 5-7 palavras)**
   - Exemplos: "História de Fundo", "Reação Pública", "Perspectiva Futura"
3. Otimização SEO:
   - Palavra-chave de Foco: "{focus_keyword}"
   - **REQUISITO CRÍTICO: A primeira frase do seu conteúdo DEVE começar com "{focus_keyword}"**
   - Exemplo: Se a palavra-chave de foco for "namorado indo", comece com: "{focus_keyword} tornou-se um tópico em alta..." ou "{focus_keyword} está fazendo manchetes..."
   - Incluir naturalmente a palavra-chave de foco 7-10 vezes no conteúdo
   - Usar a palavra-chave de foco em títulos H2 ou H3 quando relevante
4. Estilo de blog em português natural
5. Introdução envolvente para capturar o interesse dos leitores
6. Conteúdo rico em informações (organizado com tags H2, H3)
7. Conclusão natural (CTA não necessário)

Exemplo de Estrutura HTML (títulos curtos):
<p>{focus_keyword} tornou-se um tópico em alta... [primeiro parágrafo envolvente]</p>
<h2>História Principal</h2>
<p>Conteúdo...</p>
<h3>Detalhes de Fundo</h3>
<p>Conteúdo...</p>
<h3>Resposta Pública</h3>
<p>Conteúdo...</p>
<h2>O Que Vem a Seguir</h2>
<p>Conteúdo...</p>

LEMBRE-SE: Sua primeira frase DEVE começar com a palavra-chave de foco "{focus_keyword}".

Por favor, escreva um post de blog otimizado para SEO agora em formato HTML (excluindo tags <html> e <body>, apenas conteúdo):"""
}

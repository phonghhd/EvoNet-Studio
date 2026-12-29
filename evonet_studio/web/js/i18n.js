// EvoNet-Studio Pro v2.9 — Zero-Dependency 8-Language Internationalization Engine
// Languages: vi (Tiếng Việt), en (English), fr (Français), de (Deutsch),
//            ru (Русский), zh (中文), ja (日本語), ko (한국어)

export const LANGUAGES = [
  { code: "vi", short: "VI", flag: "🇻🇳", name: "Tiếng Việt" },
  { code: "en", short: "EN", flag: "🇺🇸", name: "English" },
  { code: "fr", short: "FR", flag: "🇫🇷", name: "Français" },
  { code: "de", short: "DE", flag: "🇩🇪", name: "Deutsch" },
  { code: "ru", short: "RU", flag: "🇷🇺", name: "Русский" },
  { code: "zh", short: "ZH", flag: "🇨🇳", name: "中文" },
  { code: "ja", short: "JA", flag: "🇯🇵", name: "日本語" },
  { code: "ko", short: "KO", flag: "🇰🇷", name: "한국어" },
];

const LANG_CODES = new Set(LANGUAGES.map((l) => l.code));
const LANG_STORAGE_KEY = "evonet_lang";

// Keyed UI Chrome, Navigation, Modals, View Headers & Command Palette
export const DICT = {
  // Sidebar Groups & Nav
  "nav.group.workspace": {
    vi: "Không gian làm việc",
    en: "Workspace",
    fr: "Espace de travail",
    de: "Arbeitsbereich",
    ru: "Рабочая область",
    zh: "工作空间",
    ja: "ワークスペース",
    ko: "작업 공간",
  },
  "nav.group.models": {
    vi: "Dữ liệu & Mô hình",
    en: "Data & Models",
    fr: "Données & Modèles",
    de: "Daten & Modelle",
    ru: "Данные и модели",
    zh: "数据与模型",
    ja: "データ・モデル",
    ko: "데이터 및 모델",
  },
  "nav.group.enterprise": {
    vi: "Quản trị Doanh nghiệp",
    en: "Enterprise Admin",
    fr: "Administration",
    de: "Unternehmensverwaltung",
    ru: "Корпоративное управление",
    zh: "企业管理",
    ja: "エンタープライズ管理",
    ko: "엔터프라이즈 관리",
  },
  "nav.overview": {
    vi: "Tổng quan & Giám sát",
    en: "Overview & Monitor",
    fr: "Vue d'ensemble",
    de: "Übersicht & Monitor",
    ru: "Обзор и мониторинг",
    zh: "概览与监控",
    ja: "概要・モニター",
    ko: "개요 및 모니터링",
  },
  "nav.playground": {
    vi: "AI Workspace",
    en: "AI Workspace",
    fr: "Espace IA",
    de: "KI-Workspace",
    ru: "AI Workspace",
    zh: "AI 工作台",
    ja: "AI ワークスペース",
    ko: "AI 워크스페이스",
  },
  "nav.agents": {
    vi: "Agents, Swarm & DAG",
    en: "Agents, Swarm & DAG",
    fr: "Agents, Swarm & DAG",
    de: "Agenten, Swarm & DAG",
    ru: "Агенты, Swarm и DAG",
    zh: "智能体、集群与 DAG",
    ja: "エージェント・DAG",
    ko: "에이전트, Swarm & DAG",
  },
  "nav.rag": {
    vi: "Kho tri thức RAG (.vaidb)",
    en: "RAG Knowledge Base (.vaidb)",
    fr: "Base RAG (.vaidb)",
    de: "RAG-Wissensdatenbank (.vaidb)",
    ru: "База знаний RAG (.vaidb)",
    zh: "RAG 知识库 (.vaidb)",
    ja: "RAG 知識ベース (.vaidb)",
    ko: "RAG 지식베이스 (.vaidb)",
  },
  "nav.vision": {
    vi: "Edge Vision & PII Ảnh",
    en: "Edge Vision & Visual PII",
    fr: "Vision Edge & PII Image",
    de: "Edge Vision & Bild-PII",
    ru: "Edge Vision и PII фото",
    zh: "边缘视觉与图像脱敏",
    ja: "エッジビジョン・画像PII",
    ko: "엣지 비전 & 이미지 PII",
  },
  "nav.data": {
    vi: "Dữ liệu & Data Defense",
    en: "Data & Data Defense",
    fr: "Données & Défense",
    de: "Daten & Datenschutz",
    ru: "Данные и защита",
    zh: "数据与安全防御",
    ja: "データ・防御",
    ko: "데이터 및 보안 방어",
  },
  "nav.training": {
    vi: "Huấn luyện & Căn chỉnh",
    en: "Training & Alignment",
    fr: "Entraînement & Alignement",
    de: "Training & Alignment",
    ru: "Обучение и настройка",
    zh: "训练与对齐",
    ja: "学習・アライメント",
    ko: "학습 및 정렬",
  },
  "nav.deploy": {
    vi: "Eval Gate, Registry & Deploy",
    en: "Eval Gate, Registry & Deploy",
    fr: "Évaluation, Registre & Déploiement",
    de: "Eval Gate, Registry & Deploy",
    ru: "Оценка, Реестр и Деплой",
    zh: "评测、模型库与部署",
    ja: "評価・レジストリ・展開",
    ko: "평가, 레지스트리 & 배포",
  },
  "nav.enterprise": {
    vi: "Enterprise Admin",
    en: "Enterprise Admin",
    fr: "Admin Entreprise",
    de: "Enterprise Admin",
    ru: "Enterprise Админ",
    zh: "企业管理台",
    ja: "エンタープライズ管理",
    ko: "엔터프라이즈 관리자",
  },
  "nav.enterprise_space": {
    vi: "Không gian Enterprise",
    en: "Enterprise Space",
    fr: "Espace Entreprise",
    de: "Enterprise Bereich",
    ru: "Корп. пространство",
    zh: "企业工作区",
    ja: "エンタープライズ空間",
    ko: "엔터프라이즈 공간",
  },
  "sidebar.upgrade": {
    vi: "✨ Nâng cấp Pro / Enterprise",
    en: "✨ Upgrade Pro / Enterprise",
    fr: "✨ Passer à Pro / Enterprise",
    de: "✨ Auf Pro / Enterprise upgraden",
    ru: "✨ Перейти на Pro / Enterprise",
    zh: "✨ 升级 Pro / 企业版",
    ja: "✨ Pro / Enterprise にアップグレード",
    ko: "✨ Pro / Enterprise 업그레이드",
  },
  "sidebar.account": {
    vi: "👤 Tài khoản & Quản lý máy",
    en: "👤 Account & Devices",
    fr: "👤 Compte & Appareils",
    de: "👤 Konto & Geräte",
    ru: "👤 Аккаунт и устройства",
    zh: "👤 账号与设备管理",
    ja: "👤 アカウント・端末管理",
    ko: "👤 계정 및 기기 관리",
  },
  "sidebar.license": {
    vi: "🔑 Nạp license.key / Runtime",
    en: "🔑 Load license.key / Runtime",
    fr: "🔑 Charger licence / Runtime",
    de: "🔑 Lizenz / Runtime laden",
    ru: "🔑 Лицензия / Runtime",
    zh: "🔑 导入许可证 / 运行时",
    ja: "🔑 ライセンス / Runtime",
    ko: "🔑 라이선스 / 런타임",
  },

  // Topbar
  "topbar.search": {
    vi: "Tìm nhanh…",
    en: "Quick search…",
    fr: "Recherche rapide…",
    de: "Schnellsuche…",
    ru: "Быстрый поиск…",
    zh: "快速搜索…",
    ja: "クイック検索…",
    ko: "빠른 검색…",
  },
  "topbar.jobs": {
    vi: "Jobs đang chạy",
    en: "Running jobs",
    fr: "Tâches actives",
    de: "Aktive Jobs",
    ru: "Активные задачи",
    zh: "运行中任务",
    ja: "実行中ジョブ",
    ko: "실행 중 작업",
  },
  "topbar.refresh": {
    vi: "Làm mới",
    en: "Refresh",
    fr: "Actualiser",
    de: "Aktualisieren",
    ru: "Обновить",
    zh: "刷新",
    ja: "更新",
    ko: "새로고침",
  },
  "topbar.lang_title": {
    vi: "Chọn ngôn ngữ giao diện",
    en: "Select interface language",
    fr: "Choisir la langue",
    de: "Sprache wählen",
    ru: "Выбрать язык интерфейса",
    zh: "选择界面语言",
    ja: "表示言語を選択",
    ko: "인터페이스 언어 선택",
  },
  "topbar.lang_menu_title": {
    vi: "Ngôn ngữ giao diện (8)",
    en: "Interface Language (8)",
    fr: "Langue de l'interface (8)",
    de: "Oberflächensprache (8)",
    ru: "Язык интерфейса (8)",
    zh: "界面语言（8 种）",
    ja: "表示言語（8言語）",
    ko: "인터페이스 언어 (8개)",
  },
  "topbar.theme_light": {
    vi: "Chuyển sang giao diện Sáng (Light)",
    en: "Switch to Light theme",
    fr: "Passer au thème clair",
    de: "Zum hellen Design wechseln",
    ru: "Переключить на светлую тему",
    zh: "切换为浅色主题",
    ja: "ライトテーマに切替",
    ko: "라이트 테마로 전환",
  },
  "topbar.theme_dark": {
    vi: "Chuyển sang giao diện Tối (Dark)",
    en: "Switch to Dark theme",
    fr: "Passer au thème sombre",
    de: "Zum dunklen Design wechseln",
    ru: "Переключить на тёмную тему",
    zh: "切换为深色主题",
    ja: "ダークテーマに切替",
    ko: "다크 테마로 전환",
  },
  "topbar.collapse_sidebar": {
    vi: "Thu gọn / Mở rộng thanh bên",
    en: "Collapse / Expand sidebar",
    fr: "Réduire / Agrandir le menu",
    de: "Seitenleiste ein-/ausklappen",
    ru: "Свернуть / развернуть панель",
    zh: "折叠 / 展开侧边栏",
    ja: "サイドバーを折りたたむ / 展開",
    ko: "사이드바 접기 / 펼치기",
  },
  "loading.init": {
    vi: "Đang khởi tạo EvoNet-Studio Pro...",
    en: "Initializing EvoNet-Studio Pro...",
    fr: "Initialisation d'EvoNet-Studio Pro...",
    de: "EvoNet-Studio Pro wird initialisiert...",
    ru: "Инициализация EvoNet-Studio Pro...",
    zh: "正在初始化 EvoNet-Studio Pro...",
    ja: "EvoNet-Studio Pro を初期化中...",
    ko: "EvoNet-Studio Pro 초기화 중...",
  },
  "loading.view": {
    vi: "Đang tải phân khu",
    en: "Loading workspace",
    fr: "Chargement de l'espace",
    de: "Lade Arbeitsbereich",
    ru: "Загрузка раздела",
    zh: "正在加载工作区",
    ja: "ワークスペースを読み込み中",
    ko: "작업 공간 불러오는 중",
  },
  "cmdk.action.discover": {
    vi: "Quét Ollama / LM Studio / vLLM cục bộ",
    en: "Scan local Ollama / LM Studio / vLLM",
    fr: "Scanner Ollama / LM Studio / vLLM",
    de: "Lokales Ollama / LM Studio / vLLM scannen",
    ru: "Найти локальные Ollama / LM Studio / vLLM",
    zh: "扫描本地 Ollama / LM Studio / vLLM",
    ja: "ローカル Ollama / LM Studio / vLLM を検出",
    ko: "로컬 Ollama / LM Studio / vLLM 스캔",
  },
  "cmdk.action.discover_sub": {
    vi: "Tự dò LLM chạy trên máy và gợi ý model theo RAM/VRAM",
    en: "Auto-detect local LLM servers and recommend models for your RAM/VRAM",
    fr: "Détecter les LLM locaux et suggérer des modèles selon la RAM/VRAM",
    de: "Lokale LLMs erkennen und Modelle passend zu RAM/VRAM empfehlen",
    ru: "Автопоиск локальных LLM и подбор моделей под RAM/VRAM",
    zh: "自动探测本地 LLM 并按显存/内存推荐模型",
    ja: "ローカル LLM を自動検出し、RAM/VRAM に最適なモデルを提案",
    ko: "로컬 LLM을 자동 감지하고 RAM/VRAM에 맞는 모델 추천",
  },
  "cmdk.action.doctor": {
    vi: "Chạy Chẩn đoán Sức khỏe 8 điểm (Doctor)",
    en: "Run 8-Point System Doctor",
    fr: "Lancer le diagnostic Doctor (8 points)",
    de: "8-Punkte-System-Doctor ausführen",
    ru: "Запустить диагностику Doctor (8 проверок)",
    zh: "运行 8 项系统健康体检（Doctor）",
    ja: "8項目システム診断（Doctor）を実行",
    ko: "8항목 시스템 진단 (Doctor) 실행",
  },
  "cmdk.action.doctor_sub": {
    vi: "Kiểm tra Python, RAM, Vault AES-256-GCM, SQLite WAL & Portal",
    en: "Verify Python, RAM, AES-256-GCM Vault, SQLite WAL & Portal connectivity",
    fr: "Vérifier Python, RAM, Vault AES-256-GCM, SQLite WAL & Portal",
    de: "Python, RAM, AES-256-GCM Vault, SQLite WAL & Portal prüfen",
    ru: "Проверка Python, RAM, Vault AES-256-GCM, SQLite WAL и Portal",
    zh: "检查 Python、内存、AES-256-GCM 密钥库、SQLite WAL 与 Portal",
    ja: "Python・RAM・AES-256-GCM Vault・SQLite WAL・Portal を検証",
    ko: "Python, RAM, AES-256-GCM Vault, SQLite WAL 및 Portal 점검",
  },
  "cmdk.action.freemem": {
    vi: "Giải phóng RAM / VRAM ngay",
    en: "Free RAM / VRAM Now",
    fr: "Libérer RAM / VRAM maintenant",
    de: "RAM / VRAM sofort freigeben",
    ru: "Освободить RAM / VRAM сейчас",
    zh: "立即释放 RAM / VRAM",
    ja: "今すぐ RAM / VRAM を解放",
    ko: "지금 RAM / VRAM 해제",
  },
  "cmdk.action.freemem_sub": {
    vi: "Gỡ model cục bộ nhàn rỗi và chạy Garbage Collection",
    en: "Unload idle local models and trigger Garbage Collection",
    fr: "Décharger les modèles inactifs et lancer le ramasse-miettes",
    de: "Ungenutzte Modelle entladen und Garbage Collection starten",
    ru: "Выгрузить неактивные модели и запустить сборку мусора",
    zh: "卸载空闲本地模型并触发垃圾回收",
    ja: "未使用モデルをアンロードして GC を実行",
    ko: "유휴 로컬 모델을 언로드하고 메모리 정리 실행",
  },
  "cmdk.action.theme": {
    vi: "Chuyển giao diện Sáng / Tối (Light / Dark)",
    en: "Toggle Light / Dark Theme",
    fr: "Basculer thème Clair / Sombre",
    de: "Helles / Dunkles Design umschalten",
    ru: "Переключить светлую / тёмную тему",
    zh: "切换浅色 / 深色主题",
    ja: "ライト / ダークテーマを切替",
    ko: "라이트 / 다크 테마 전환",
  },
  "cmdk.action.theme_sub": {
    vi: "Lưu tự động theo trình duyệt",
    en: "Saved automatically per browser",
    fr: "Enregistré automatiquement dans le navigateur",
    de: "Wird automatisch im Browser gespeichert",
    ru: "Сохраняется автоматически в браузере",
    zh: "自动保存至本地浏览器",
    ja: "ブラウザに自動保存されます",
    ko: "브라우저에 자동 저장됨",
  },
  "cmdk.action.license": {
    vi: "Nạp license.key / Cài Enterprise Runtime",
    en: "Load license.key / Install Enterprise Runtime",
    fr: "Charger license.key / Installer Runtime",
    de: "license.key laden / Enterprise Runtime installieren",
    ru: "Загрузить license.key / Enterprise Runtime",
    zh: "导入 license.key / 安装企业运行时",
    ja: "license.key 読込 / Enterprise Runtime 導入",
    ko: "license.key 불러오기 / Enterprise 런타임 설치",
  },
  "cmdk.action.license_sub": {
    vi: "Kích hoạt Offline hoặc tải Cython .whl 1-Click",
    en: "Offline activation or 1-Click Cython .whl installer",
    fr: "Activation hors-ligne ou installation Cython .whl en 1 clic",
    de: "Offline-Aktivierung oder 1-Klick Cython-.whl-Installation",
    ru: "Офлайн-активация или установка Cython .whl в 1 клик",
    zh: "离线激活或一键安装 Cython .whl",
    ja: "オフライン認証またはワンクリック Cython .whl 導入",
    ko: "오프라인 인증 또는 원클릭 Cython .whl 설치",
  },
  "cmdk.switch_lang": {
    vi: "Đổi ngôn ngữ giao diện sang",
    en: "Switch interface language to",
    fr: "Passer l'interface en",
    de: "Oberflächensprache wechseln zu",
    ru: "Сменить язык интерфейса на",
    zh: "将界面语言切换为",
    ja: "表示言語を切替:",
    ko: "인터페이스 언어 변경:",
  },
  "cmdk.empty": {
    vi: "Không tìm thấy lệnh phù hợp với",
    en: "No matching command found for",
    fr: "Aucune commande trouvée pour",
    de: "Kein passender Befehl gefunden für",
    ru: "Команда не найдена для",
    zh: "未找到匹配的命令：",
    ja: "一致するコマンドが見つかりません:",
    ko: "일치하는 명령을 찾을 수 없습니다:",
  },

  // View Titles & Subtitles
  "view.overview.title": {
    vi: "Tổng quan & Giám sát Hệ thống",
    en: "System Overview & Monitor",
    fr: "Vue d'ensemble & Surveillance",
    de: "Systemübersicht & Monitoring",
    ru: "Обзор и мониторинг системы",
    zh: "系统概览与监控",
    ja: "システム概要・モニター",
    ko: "시스템 개요 및 모니터링",
  },
  "view.overview.sub": {
    vi: "Theo dõi phần cứng, kiểm tra sức khỏe 8 điểm (Doctor), quét Ollama cục bộ & tiến trình nền",
    en: "Hardware telemetry, 8-point System Doctor, local Ollama discovery & async job queues",
    fr: "Télémétrie matérielle, Doctor 8 points, détection Ollama locale et tâches asynchrones",
    de: "Hardware-Telemetrie, 8-Punkte-Doctor, lokale Ollama-Erkennung & Hintergrundjobs",
    ru: "Телеметрия оборудования, 8-пунктный Doctor, поиск Ollama и фоновые задачи",
    zh: "硬件监控、8项系统体检（Doctor）、本地 Ollama 自动发现与后台任务队列",
    ja: "ハードウェア監視、8項目 Doctor 診断、ローカル Ollama 検出・非同期ジョブ",
    ko: "하드웨어 모니터링, 8항목 Doctor 진단, 로컬 Ollama 탐색 및 백그라운드 작업",
  },
  "view.playground.title": {
    vi: "Sử dụng Model AI (Model Runner & Playground)",
    en: "AI Model Runner & Playground",
    fr: "Exécution de Modèles IA & Playground",
    de: "KI-Modell-Runner & Playground",
    ru: "Запуск ИИ-моделей и Playground",
    zh: "AI 模型运行与演练场",
    ja: "AI モデル実行 & プレイグラウンド",
    ko: "AI 모델 실행 & 플레이그라운드",
  },
  "view.playground.sub": {
    vi: "Chạy trực tiếp Model Hugging Face 2025–2026 (Qwen3, Gemma 3, Llama 4, DeepSeek-R1), Model đã Fine-Tune / LoRA, Ollama & Cloud API",
    en: "Run latest 2025–2026 Hugging Face Base models (Qwen3, Gemma 3, Llama 4, DeepSeek-R1), your Fine-Tuned / LoRA models, Ollama & Cloud APIs",
    fr: "Exécutez les modèles Hugging Face 2025–2026 (Qwen3, Gemma 3, Llama 4, DeepSeek-R1), vos modèles Fine-Tunés / LoRA, Ollama & API Cloud",
    de: "Starten Sie 2025–2026 Hugging Face Basismodelle (Qwen3, Gemma 3, Llama 4, DeepSeek-R1), eigene Fine-Tuned-/LoRA-Modelle, Ollama & Cloud-APIs",
    ru: "Запускайте новейшие модели Hugging Face 2025–2026 (Qwen3, Gemma 3, Llama 4, DeepSeek-R1), свои Fine-Tuned / LoRA, Ollama и Cloud API",
    zh: "直接运行 2025–2026 Hugging Face 开源基座模型（Qwen3、Gemma 3、Llama 4、DeepSeek-R1）、自微调 / LoRA 模型、Ollama 与云端 API",
    ja: "最新 2025–2026 Hugging Face モデル（Qwen3・Gemma 3・Llama 4・DeepSeek-R1）、自社 Fine-Tune / LoRA、Ollama・クラウド API を直接実行",
    ko: "최신 2025–2026 Hugging Face 모델(Qwen3, Gemma 3, Llama 4, DeepSeek-R1), 파인튜닝/LoRA 모델, Ollama 및 클라우드 API 실행",
  },
  "view.data.title": {
    vi: "Dữ liệu, DataLake & Data Defense",
    en: "Data, DataLake & Data Defense",
    fr: "Données, DataLake & Data Defense",
    de: "Daten, DataLake & Data Defense",
    ru: "Данные, DataLake и Data Defense",
    zh: "数据、数据湖与安全防御",
    ja: "データ・DataLake・データ防御",
    ko: "데이터, DataLake 및 데이터 방어",
  },
  "view.data.sub": {
    vi: "Nạp & tạo bộ dữ liệu SFT/GRPO/DPO, quét rò rỉ PII / Backdoor và làm sạch dữ liệu tự động",
    en: "Build SFT/GRPO/DPO recipes, scan PII/Backdoors, image CDR & automated dataset cleaning",
    fr: "Créer des jeux SFT/GRPO/DPO, analyser PII/Backdoor et nettoyer les données automatiquement",
    de: "SFT/GRPO/DPO-Datensätze erstellen, PII/Backdoors scannen & Daten automatisch bereinigen",
    ru: "Создание датасетов SFT/GRPO/DPO, поиск PII/бэкдоров и автоматическая очистка",
    zh: "构建 SFT/GRPO/DPO 数据集、PII/后门扫描及自动化清洗",
    ja: "SFT/GRPO/DPO データ作成、PII・バックドア検査および自動クレンジング",
    ko: "SFT/GRPO/DPO 데이터셋 생성, PII/백도어 스캔 및 자동 정제",
  },
  "view.training.title": {
    vi: "Huấn luyện, Căn chỉnh & Cụm GPU",
    en: "Training, Alignment & GPU Cluster",
    fr: "Entraînement, Alignement & Cluster GPU",
    de: "Training, Alignment & GPU-Cluster",
    ru: "Обучение, выравнивание и GPU-кластер",
    zh: "模型训练、对齐与 GPU 集群",
    ja: "学習・アライメント・GPU クラスター",
    ko: "학습, 정렬 및 GPU 클러스터",
  },
  "view.training.sub": {
    vi: "Tinh chỉnh QLoRA / DoRA / DPO / GRPO, ước tính VRAM 8GB–80GB và lập kế hoạch Multi-Node GPU",
    en: "Fine-tune QLoRA / DoRA / DPO / GRPO, 8GB–80GB VRAM planner & Multi-Node GPU orchestration",
    fr: "Fine-tuning QLoRA / DoRA / DPO / GRPO, planificateur VRAM 8–80 Go et multi-nœuds GPU",
    de: "QLoRA / DoRA / DPO / GRPO Fine-Tuning, 8–80 GB VRAM-Planer & Multi-Node-GPU",
    ru: "Дообучение QLoRA / DoRA / DPO / GRPO, планировщик VRAM 8–80 ГБ и Multi-Node GPU",
    zh: "QLoRA / DoRA / DPO / GRPO 微调、8GB–80GB 显存规划及多节点 GPU 编排",
    ja: "QLoRA / DoRA / DPO / GRPO ファインチューニング、VRAM 予測・マルチノード GPU",
    ko: "QLoRA / DoRA / DPO / GRPO 파인튜닝, 8–80GB VRAM 플래너 및 멀티노드 GPU",
  },
  "view.rag.title": {
    vi: "RAG Studio & Kho Tri Thức .vaidb",
    en: "RAG Studio & .vaidb Knowledge Base",
    fr: "RAG Studio & Base de connaissances .vaidb",
    de: "RAG Studio & .vaidb Wissensdatenbank",
    ru: "RAG Студия и база знаний .vaidb",
    zh: "RAG 工作室与 .vaidb 知识库",
    ja: "RAG スタジオ・.vaidb ナレッジベース",
    ko: "RAG 스튜디오 및 .vaidb 지식 베이스",
  },
  "view.rag.sub": {
    vi: "Tải lên PDF/Word/Excel/OCR, tìm kiếm lai HNSW + GraphRAG, trích dẫn nguồn & chấm điểm RAGAS",
    en: "Upload PDF/Word/Excel/OCR, hybrid HNSW + GraphRAG search, source citations & RAGAS scoring",
    fr: "Importer PDF/Word/Excel/OCR, recherche hybride HNSW + GraphRAG, citations & score RAGAS",
    de: "PDF/Word/Excel/OCR hochladen, HNSW + GraphRAG Hybridsuche, Quellen & RAGAS-Bewertung",
    ru: "Загрузка PDF/Word/Excel/OCR, гибридный поиск HNSW + GraphRAG, цитаты и RAGAS",
    zh: "上传 PDF/Word/Excel/OCR，HNSW + GraphRAG 混合检索、引用溯源与 RAGAS 评测",
    ja: "PDF/Word/Excel/OCR 取込、HNSW + GraphRAG ハイブリッド検索・出典引用・RAGAS 評価",
    ko: "PDF/Word/Excel/OCR 업로드, HNSW + GraphRAG 하이브리드 검색, 출처 인용 및 RAGAS 평가",
  },
  "view.vision.title": {
    vi: "Edge Vision, Che PII Ảnh (NĐ 13) & Multimodal .vaidb",
    en: "Edge Vision, Visual PII Shield & Multimodal .vaidb",
    fr: "Vision Edge, Protection PII Image & .vaidb Multimodal",
    de: "Edge Vision, Bild-PII-Schutz & Multimodales .vaidb",
    ru: "Edge Vision, защита PII на фото и мультимодальный .vaidb",
    zh: "边缘视觉、图像隐私脱敏与多模态 .vaidb",
    ja: "エッジビジョン・画像PII保護 & マルチモーダル .vaidb",
    ko: "엣지 비전, 이미지 PII 보호 및 멀티모달 .vaidb",
  },
  "view.vision.sub": {
    vi: "Tách bố cục BFS (dấu đỏ/chữ ký/bảng), tự xoay thẳng scan, che mờ khuôn mặt/CCCD NĐ 13 & tìm kiếm ảnh đa phương thức 100% cục bộ",
    en: "Zero-GPU BFS layout detection (stamps/signatures/tables), auto-deskew, Decree 13 face/ID redaction & persistent multimodal .vaidb search",
    fr: "Mise en page BFS sans GPU, redressement auto, masquage PII visage/tampon & recherche multimodale .vaidb",
    de: "Zero-GPU BFS-Layoutanalyse, Auto-Deskew, Gesichts-/Stempel-Schwärzung & multimodale .vaidb-Suche",
    ru: "BFS-анализ документов без GPU, выравнивание, скрытие лиц/печатей и мультимодальный поиск .vaidb",
    zh: "零 GPU BFS 文档版面分析、自动纠偏、人脸/印章脱敏与持久化多模态 .vaidb 检索",
    ja: "Zero-GPU BFSレイアウト解析・自動傾き補正・顔/印鑑マスキング＆マルチモーダル.vaidb検索",
    ko: "Zero-GPU BFS 문서 레이아웃, 자동 기울기 보정, 얼굴/도장 마스킹 및 멀티모달 .vaidb 검색",
  },
  "view.agents.title": {
    vi: "Agents, Swarm, Workflow DAG & Arena",
    en: "Agents, Swarm, Workflow DAG & Arena",
    fr: "Agents, Swarm, Workflow DAG & Arène",
    de: "Agenten, Swarm, Workflow-DAG & Arena",
    ru: "Агенты, Swarm, Workflow DAG и Арена",
    zh: "多智能体、DAG 工作流与竞技场",
    ja: "エージェント・Swarm・DAG・アリーナ",
    ko: "에이전트, Swarm, DAG & 아레나",
  },
  "view.agents.sub": {
    vi: "Thư viện Prompt phòng ban, đa tác tử Swarm, luồng LLMOps DAG, phòng đấu Arena & Data Flywheel",
    en: "Department Prompt Library, Multi-Agent Swarm, LLMOps DAG workflows, Model Arena & Data Flywheel",
    fr: "Bibliothèque de prompts, Swarm multi-agents, DAG LLMOps, Arène et Data Flywheel",
    de: "Prompt-Bibliothek, Multi-Agent-Swarm, LLMOps-DAG, Modell-Arena & Data Flywheel",
    ru: "Библиотека промптов, Swarm-агенты, DAG-потоки, Арена моделей и Data Flywheel",
    zh: "部门提示词库、多智能体集群、LLMOps DAG 编排、模型竞技场与数据飞轮",
    ja: "プロンプト集、マルチエージェント Swarm・DAG・アリーナ・Data Flywheel",
    ko: "프롬프트 라이브러리, 멀티 에이전트 Swarm, DAG 워크플로우, 아레나 및 Data Flywheel",
  },
  "view.deploy.title": {
    vi: "Eval Gate, Model Registry & 1-Click Deploy",
    en: "Eval Gate, Model Registry & 1-Click Deploy",
    fr: "Eval Gate, Registre de modèles & Déploiement",
    de: "Eval Gate, Model Registry & 1-Click Deploy",
    ru: "Eval Gate, Реестр моделей и 1-Click Деплой",
    zh: "评测门禁、模型注册表与一键部署",
    ja: "Eval Gate・モデルレジストリ・ワンクリック展開",
    ko: "Eval Gate, 모델 레지스트리 및 원클릭 배포",
  },
  "view.deploy.sub": {
    vi: "Kiểm định chất lượng 4 trục, quản lý phiên bản mô hình, xuất GGUF/ONNX & bật OpenAI API Server",
    en: "4-axis quality gate, model versioning & rollback, GGUF/ONNX export & OpenAI API Server",
    fr: "Contrôle qualité 4 axes, versionnage, export GGUF/ONNX et serveur API OpenAI",
    de: "4-Achsen-Qualitätsprüfung, Modellversionierung, GGUF/ONNX-Export & OpenAI-API-Server",
    ru: "4-осевой контроль качества, версионирование, экспорт GGUF/ONNX и OpenAI API-сервер",
    zh: "四维质量评测、模型版本与回滚、GGUF/ONNX 导出及 OpenAI API 服务",
    ja: "4軸品質ゲート、モデル版管理、GGUF/ONNX 書き出し・OpenAI API サーバー",
    ko: "4축 품질 검증, 모델 버전 관리, GGUF/ONNX 내보내기 및 OpenAI API 서버",
  },
  "view.enterprise.title": {
    vi: "Enterprise Admin Console",
    en: "Enterprise Admin Console",
    fr: "Console d'administration Enterprise",
    de: "Enterprise-Admin-Konsole",
    ru: "Консоль администратора Enterprise",
    zh: "企业级管理控制台",
    ja: "エンタープライズ管理コンソール",
    ko: "엔터프라이즈 관리자 콘솔",
  },
  "view.enterprise.sub": {
    vi: "Bản quyền Schnorr • RBAC & 2FA • AI Privacy Proxy • Multi-Tenant • MCP Hub & Cụm HA",
    en: "Schnorr Licensing • RBAC & 2FA • AI Privacy Proxy • Multi-Tenant • MCP Hub & HA Cluster",
    fr: "Licences Schnorr • RBAC & 2FA • Proxy confidentialité IA • Multi-Tenant • MCP & Cluster HA",
    de: "Schnorr-Lizenz • RBAC & 2FA • KI-Privacy-Proxy • Multi-Tenant • MCP Hub & HA-Cluster",
    ru: "Лицензии Schnorr • RBAC и 2FA • Privacy Proxy • Multi-Tenant • MCP Hub и HA-кластер",
    zh: "Schnorr 许可 • RBAC 与 2FA • AI 隐私代理 • 多租户 • MCP 中心与高可用集群",
    ja: "Schnorr ライセンス • RBAC・2FA • AI プライバシープロキシ • マルチテナント・HA クラスター",
    ko: "Schnorr 라이선스 • RBAC & 2FA • AI 프라이버시 프록시 • 멀티테넌트 • MCP & HA 클러스터",
  },
  "view.enterprise.user_sub": {
    vi: "Hồ sơ RBAC SSO • Kho tri thức Tenant được cấp • Trợ lý Pháp lý & Trích xuất • MCP Tools",
    en: "RBAC SSO Profile • Assigned Tenant Knowledge Base • Legal & Doc Extractor • MCP Tools",
    fr: "Profil RBAC SSO • Base Tenant assignée • Assistant juridique & Extracteur • Outils MCP",
    de: "RBAC-SSO-Profil • Zugewiesene Tenant-Wissensbasis • Rechts- & Dokumentenassistent • MCP",
    ru: "Профиль RBAC SSO • База знаний тенанта • Юридический ассистент и экстрактор • MCP",
    zh: "RBAC SSO 资料 • 已分配租户知识库 • 合同法务与文档抽取 • MCP 工具",
    ja: "RBAC SSO プロフィール • 割当テナント知識ベース • 法務・文書抽出 • MCP ツール",
    ko: "RBAC SSO 프로필 • 할당된 테넌트 지식베이스 • 법무/문서 추출 • MCP 도구",
  },

  // Command Palette
  "cmdk.placeholder": {
    vi: "Tìm trang, công cụ hoặc thao tác nhanh (VD: chat, ollama, doctor, backup, 2fa, english)...",
    en: "Search pages, tools or quick actions (e.g. chat, ollama, doctor, backup, 2fa, vietnamese)...",
    fr: "Rechercher pages, outils ou actions rapides (ex: chat, ollama, doctor, backup, 2fa)...",
    de: "Seiten, Werkzeuge oder Schnellaktionen suchen (z.B. chat, ollama, doctor, backup, 2fa)...",
    ru: "Поиск разделов и быстрых команд (напр. chat, ollama, doctor, backup, 2fa)...",
    zh: "搜索页面、工具或快捷操作（如 chat、ollama、doctor、backup、2fa）...",
    ja: "ページ・ツール・クイック操作を検索（例: chat, ollama, doctor, backup, 2fa）...",
    ko: "페이지, 도구 또는 빠른 작업 검색 (예: chat, ollama, doctor, backup, 2fa)...",
  },
  "cmdk.move": { vi: "Di chuyển", en: "Navigate", fr: "Naviguer", de: "Navigieren", ru: "Навигация", zh: "移动", ja: "移動", ko: "이동" },
  "cmdk.select": { vi: "Chọn", en: "Select", fr: "Choisir", de: "Auswählen", ru: "Выбрать", zh: "选择", ja: "決定", ko: "선택" },
  "cmdk.close": { vi: "Đóng", en: "Close", fr: "Fermer", de: "Schließen", ru: "Закрыть", zh: "关闭", ja: "閉じる", ko: "닫기" },

  // Login Modal
  "login.title": {
    vi: "Đăng nhập EvoNet-Studio Enterprise",
    en: "Sign in to EvoNet-Studio Enterprise",
    fr: "Connexion à EvoNet-Studio Enterprise",
    de: "Bei EvoNet-Studio Enterprise anmelden",
    ru: "Вход в EvoNet-Studio Enterprise",
    zh: "登录 EvoNet-Studio 企业版",
    ja: "EvoNet-Studio Enterprise にログイン",
    ko: "EvoNet-Studio Enterprise 로그인",
  },
  "login.sub": {
    vi: "Hỗ trợ tài khoản EvoNet Portal hoặc tài khoản RBAC nội bộ",
    en: "Supports EvoNet Portal account or local On-Premise RBAC account",
    fr: "Prend en charge le compte EvoNet Portal ou un compte RBAC local",
    de: "Unterstützt EvoNet Portal-Konto oder lokales RBAC-Konto",
    ru: "Поддерживается аккаунт EvoNet Portal или локальный RBAC-аккаунт",
    zh: "支持 EvoNet Portal 账号或本地私有化 RBAC 账号",
    ja: "EvoNet Portal アカウントまたはローカル RBAC アカウント対応",
    ko: "EvoNet Portal 계정 또는 로컬 RBAC 계정 지원",
  },
  "login.user": { vi: "Email Portal / Tài khoản RBAC", en: "Portal Email / RBAC Username", fr: "E-mail Portal / Compte RBAC", de: "Portal-E-Mail / RBAC-Benutzer", ru: "Email Portal / Логин RBAC", zh: "Portal 邮箱 / RBAC 用户名", ja: "Portal メール / RBAC ユーザー名", ko: "Portal 이메일 / RBAC 계정" },
  "login.pass": { vi: "Mật khẩu", en: "Password", fr: "Mot de passe", de: "Passwort", ru: "Пароль", zh: "密码", ja: "パスワード", ko: "비밀번호" },
  "login.totp": { vi: "Mã xác thực 2FA / TOTP (bỏ trống nếu chưa bật)", en: "2FA / TOTP Code (leave blank if disabled)", fr: "Code 2FA / TOTP (vide si désactivé)", de: "2FA / TOTP-Code (leer lassen falls inaktiv)", ru: "Код 2FA / TOTP (если включён)", zh: "2FA / TOTP 验证码（未启用请留空）", ja: "2FA / TOTP コード（未設定時は空欄）", ko: "2FA / TOTP 코드 (미사용 시 비워둠)" },
  "login.submit": { vi: "🔓 Đăng nhập Enterprise SSO", en: "🔓 Sign In with Enterprise SSO", fr: "🔓 Connexion SSO Entreprise", de: "🔓 Mit Enterprise SSO anmelden", ru: "🔓 Войти через Enterprise SSO", zh: "🔓 登录企业 SSO", ja: "🔓 Enterprise SSO でログイン", ko: "🔓 Enterprise SSO 로그인" },
  "login.forgot": { vi: "🔑 Quên mật khẩu Portal?", en: "🔑 Forgot Portal Password?", fr: "🔑 Mot de passe oublié ?", de: "🔑 Portal-Passwort vergessen?", ru: "🔑 Забыли пароль Portal?", zh: "🔑 忘记 Portal 密码？", ja: "🔑 パスワードをお忘れですか？", ko: "🔑 비밀번호를 잊으셨나요?" },

  // Shared ErrorBoundary keys (synchronized with frontend/src/i18n/translations.ts)
  "err.boundary.title_prefix": {
    vi: "⚠️ Không thể hiển thị",
    en: "⚠️ Unable to render",
    fr: "⚠️ Impossible d'afficher",
    de: "⚠️ Darstellung fehlgeschlagen:",
    ru: "⚠️ Не удалось отобразить",
    zh: "⚠️ 无法渲染组件",
    ja: "⚠️ 表示できません:",
    ko: "⚠️ 표시할 수 없음:",
  },
  "err.boundary.default_name": {
    vi: "giao diện",
    en: "component",
    fr: "le composant",
    de: "Komponente",
    ru: "компонент",
    zh: "界面",
    ja: "コンポーネント",
    ko: "화면 구성 요소",
  },
  "err.boundary.subtitle": {
    vi: "Đã xảy ra lỗi ngoài ý muốn trong thành phần giao diện. Dữ liệu phiên làm việc của bạn vẫn an toàn.",
    en: "An unexpected UI error occurred in this panel. Your session data remains safe.",
    fr: "Une erreur d'interface inattendue s'est produite. Vos données de session restent intactes.",
    de: "In dieser Komponente ist ein unerwarteter UI-Fehler aufgetreten. Ihre Sitzungsdaten bleiben sicher.",
    ru: "Произошла непредвиденная ошибка интерфейса. Данные вашей сессии в безопасности.",
    zh: "界面组件发生意外错误，您的会话数据仍然安全。",
    ja: "UI コンポーネントで予期しないエラーが発生しました。セッションデータは安全です。",
    ko: "UI 구성 요소에서 예기치 않은 오류가 발생했습니다. 세션 데이터는 안전합니다.",
  },
  "err.boundary.unknown": {
    vi: "Lỗi hiển thị không xác định.",
    en: "Unknown rendering error.",
    fr: "Erreur d'affichage inconnue.",
    de: "Unbekannter Darstellungsfehler.",
    ru: "Неизвестная ошибка отображения.",
    zh: "未知渲染错误。",
    ja: "不明なレンダリングエラー。",
    ko: "알 수 없는 렌더링 오류입니다.",
  },
  "err.boundary.retry": {
    vi: "🔄 Thử tải lại thành phần",
    en: "🔄 Reload component",
    fr: "🔄 Recharger le composant",
    de: "🔄 Komponente neu laden",
    ru: "🔄 Перезагрузить компонент",
    zh: "🔄 重新加载组件",
    ja: "🔄 コンポーネントを再読み込み",
    ko: "🔄 구성 요소 다시 불러오기",
  },
};

// Dynamic Phrase Dictionary for automatic live translation of rendered View DOM across all 7 workspaces
const PHRASES = [
  // Overview & Onboarding
  ["Trợ lý Khởi đầu Nhanh (3 Bước làm chủ EvoNet-Studio)", { en: "Quick-Start Assistant (3 Steps to Master EvoNet-Studio)", fr: "Assistant de démarrage rapide (3 étapes)", de: "Schnellstart-Assistent (3 Schritte für EvoNet-Studio)", ru: "Мастер быстрого старта (3 шага)", zh: "快速上手向导（3步掌握 EvoNet-Studio）", ja: "クイックスタートガイド（3ステップ）", ko: "빠른 시작 마법사 (3단계)" }],
  ["Thiết lập nhanh mô hình AI, kho tài liệu nội bộ & trải nghiệm Chat/Gateway ngay trong vài phút.", { en: "Configure your AI model, private document knowledge base & Chat/Gateway in minutes.", fr: "Configurez votre modèle IA, vos documents internes et le Chat/Gateway en quelques minutes.", de: "Richten Sie KI-Modell, interne Wissensbasis und Chat/Gateway in wenigen Minuten ein.", ru: "Настройте ИИ-модель, базу знаний и Чат/Шлюз за несколько минут.", zh: "几分钟内完成 AI 模型、私有知识库与对话网关配置。", ja: "AI モデル、社内ナレッジベース、チャット/ゲートウェイを数分で設定します。", ko: "몇 분 만에 AI 모델, 내부 문서 지식베이스 및 채팅/게이트웨이를 설정하세요." }],
  ["Ẩn hướng dẫn", { en: "Hide guide", fr: "Masquer", de: "Ausblenden", ru: "Скрыть", zh: "隐藏向导", ja: "ガイドを隠す", ko: "가이드 숨기기" }],
  ["Hiện lại Hướng dẫn Khởi đầu 3 bước", { en: "Show 3-Step Quick-Start Guide", fr: "Afficher le guide en 3 étapes", de: "3-Schritte-Anleitung anzeigen", ru: "Показать гид быстрого старта", zh: "重新显示3步入门向导", ja: "3ステップガイドを再表示", ko: "3단계 가이드 다시 보기" }],
  ["Kết nối Nguồn LLM", { en: "Connect LLM Engine", fr: "Connecter le LLM", de: "LLM-Quelle verbinden", ru: "Подключить LLM", zh: "连接大语言模型", ja: "LLM ソースを接続", ko: "LLM 엔진 연결" }],
  ["Nạp Tài liệu Đầu tiên", { en: "Upload First Document", fr: "Importer un document", de: "Erstes Dokument laden", ru: "Загрузить документ", zh: "导入首个文档", ja: "最初の文書を登録", ko: "첫 문서 업로드" }],
  ["Chat AI & Mở Gateway / Bots", { en: "AI Chat & Launch Gateway / Bots", fr: "Chat IA & Lancer Gateway / Bots", de: "KI-Chat & Gateway / Bots starten", ru: "ИИ-Чат и запуск Шлюза / Ботов", zh: "AI 对话与开启网关/机器人", ja: "AI チャット・Gateway / Bot 起動", ko: "AI 채팅 및 게이트웨이/봇 시작" }],
  ["Mở Chat & Cấu hình LLM", { en: "Open Chat & LLM Config", fr: "Ouvrir Chat & Config LLM", de: "Chat & LLM öffnen", ru: "Открыть Чат и LLM", zh: "打开对话与模型配置", ja: "チャット・LLM設定を開く", ko: "채팅 및 LLM 설정 열기" }],
  ["Mở RAG Studio", { en: "Open RAG Studio", fr: "Ouvrir RAG Studio", de: "RAG Studio öffnen", ru: "Открыть RAG Студию", zh: "打开 RAG 知识库", ja: "RAG スタジオを開く", ko: "RAG 스튜디오 열기" }],
  ["Bắt đầu ngay", { en: "Get Started", fr: "Commencer", de: "Jetzt starten", ru: "Начать", zh: "立即开始", ja: "今すぐ開始", ko: "지금 시작하기" }],
  ["Quét Ollama / LLM", { en: "Scan Local Ollama / LLM", fr: "Scanner Ollama / LLM", de: "Ollama / LLM scannen", ru: "Найти Ollama / LLM", zh: "扫描本地 Ollama / LLM", ja: "ローカル Ollama / LLM 検出", ko: "로컬 Ollama / LLM 스캔" }],
  ["Chạy Doctor", { en: "Run Doctor", fr: "Lancer Doctor", de: "Doctor ausführen", ru: "Запустить Doctor", zh: "运行系统体检", ja: "Doctor 診断", ko: "Doctor 진단 실행" }],
  ["Giải phóng RAM", { en: "Free RAM/VRAM", fr: "Libérer RAM", de: "RAM freigeben", ru: "Очистить RAM", zh: "释放内存", ja: "メモリ解放", ko: "메모리 해제" }],
  ["Tiến trình Nền (Async JobManager)", { en: "Background Jobs (Async JobManager)", fr: "Tâches de fond (JobManager)", de: "Hintergrundjobs (JobManager)", ru: "Фоновые задачи (JobManager)", zh: "后台异步任务队列", ja: "バックグラウンドジョブ", ko: "백그라운드 작업" }],
  ["Sức khỏe Hệ thống & LLM cục bộ", { en: "System Health & Local LLMs", fr: "Santé système & LLM locaux", de: "Systemzustand & Lokale LLMs", ru: "Состояние системы и локальные LLM", zh: "系统健康体检与本地 LLM", ja: "システム診断・ローカル LLM", ko: "시스템 상태 및 로컬 LLM" }],
  ["Kết quả Doctor 8 điểm", { en: "8-Point System Doctor", fr: "Diagnostic Doctor (8 points)", de: "8-Punkte-System-Doctor", ru: "Результаты Doctor (8 проверок)", zh: "8 项系统体检结果", ja: "8項目 Doctor 診断結果", ko: "8항목 Doctor 진단 결과" }],
  ["Theo dõi thời gian thực", { en: "Real-time telemetry", fr: "Télémétrie temps réel", de: "Echtzeit-Telemetrie", ru: "Телеметрия в реальном времени", zh: "实时监控", ja: "リアルタイム監視", ko: "실시간 모니터링" }],
  ["Ước tính điện & GPU", { en: "Power & GPU cost estimate", fr: "Estimation énergie & GPU", de: "Strom- & GPU-Schätzung", ru: "Оценка питания и GPU", zh: "电费与 GPU 成本估算", ja: "電力・GPU コスト試算", ko: "전력 및 GPU 비용 추정" }],
  ["Chưa có tiến trình nền nào được chạy.", { en: "No background jobs have been run yet.", fr: "Aucune tâche de fond exécutée.", de: "Noch keine Hintergrundjobs gestartet.", ru: "Фоновые задачи ещё не запускались.", zh: "尚未运行任何后台任务。", ja: "実行されたバックグラウンドジョブはありません。", ko: "아직 실행된 백그라운드 작업이 없습니다." }],
  ["Xem dữ liệu kỹ thuật thô (Raw JSON / Status Map / Prometheus)", { en: "Inspect Raw Technical Data (JSON / Status Map / Prometheus)", fr: "Voir les données techniques brutes (JSON / Prometheus)", de: "Technische Rohdaten anzeigen (JSON / Prometheus)", ru: "Показать сырые технические данные (JSON / Prometheus)", zh: "查看原始技术数据（JSON / Status Map / Prometheus）", ja: "生データ表示（JSON / Status Map / Prometheus）", ko: "원시 기술 데이터 보기 (JSON / Prometheus)" }],
  ["Kết nối 1-Click vào Chat", { en: "1-Click Connect to Chat", fr: "Connexion 1-Clic au Chat", de: "1-Klick mit Chat verbinden", ru: "Подключить к Чату в 1 клик", zh: "一键接入对话", ja: "チャットにワンクリック接続", ko: "채팅에 원클릭 연결" }],
  ["Tải lại", { en: "Reload", fr: "Recharger", de: "Neu laden", ru: "Обновить", zh: "重新加载", ja: "再読み込み", ko: "새로고침" }],
  ["JSON Chẩn đoán", { en: "Diagnostics JSON", fr: "JSON Diagnostic", de: "Diagnose-JSON", ru: "JSON диагностики", zh: "诊断 JSON", ja: "診断 JSON", ko: "진단 JSON" }],

  // Common Buttons, Table Headers & Form Labels
  ["Loại", { en: "Type", fr: "Type", de: "Typ", ru: "Тип", zh: "类型", ja: "種類", ko: "유형" }],
  ["Trạng thái", { en: "Status", fr: "Statut", de: "Status", ru: "Статус", zh: "状态", ja: "ステータス", ko: "상태" }],
  ["Tiến độ", { en: "Progress", fr: "Progrès", de: "Fortschritt", ru: "Прогресс", zh: "进度", ja: "進捗", ko: "진행률" }],
  ["Thao tác", { en: "Actions", fr: "Actions", de: "Aktionen", ru: "Действия", zh: "操作", ja: "操作", ko: "작업" }],
  ["Thời gian", { en: "Time", fr: "Heure", de: "Zeit", ru: "Время", zh: "时间", ja: "時刻", ko: "시간" }],
  ["Phòng ban", { en: "Department", fr: "Département", de: "Abteilung", ru: "Отдел", zh: "部门", ja: "部署", ko: "부서" }],
  ["Kích thước", { en: "Size", fr: "Taille", de: "Größe", ru: "Размер", zh: "大小", ja: "サイズ", ko: "크기" }],
  ["Định dạng", { en: "Format", fr: "Format", de: "Format", ru: "Формат", zh: "格式", ja: "形式", ko: "형식" }],
  ["Đóng", { en: "Close", fr: "Fermer", de: "Schließen", ru: "Закрыть", zh: "关闭", ja: "閉じる", ko: "닫기" }],
  ["Hủy", { en: "Cancel", fr: "Annuler", de: "Abbrechen", ru: "Отмена", zh: "取消", ja: "キャンセル", ko: "취소" }],
  ["Xem log", { en: "View logs", fr: "Voir logs", de: "Logs ansehen", ru: "Логи", zh: "查看日志", ja: "ログ表示", ko: "로그 보기" }],

  // Subtabs across Data, Training, RAG, Agents, Deploy
  ["DataLake & DVC Preview", { en: "DataLake & DVC Preview", fr: "DataLake & Aperçu DVC", de: "DataLake & DVC-Vorschau", ru: "DataLake и предпросмотр DVC", zh: "数据湖与 DVC 预览", ja: "DataLake・DVC プレビュー", ko: "DataLake 및 DVC 미리보기" }],
  ["Data Recipes (Docs → Dataset)", { en: "Data Recipes (Docs → Dataset)", fr: "Recettes de données (Docs → Dataset)", de: "Daten-Rezepte (Docs → Dataset)", ru: "Рецепты данных (Документы → Датасет)", zh: "数据配方（文档 → 数据集）", ja: "データレシピ（文書 → データセット）", ko: "데이터 레시피 (문서 → 데이터셋)" }],
  ["Data Defense, Cleaner & CDR Ảnh", { en: "Data Defense, Cleaner & Image CDR", fr: "Défense des données & CDR Image", de: "Datenschutz, Bereinigung & Bild-CDR", ru: "Защита данных, очистка и CDR", zh: "数据安全防御、清洗与图像 CDR", ja: "データ防御・クレンジング・画像 CDR", ko: "데이터 방어, 정제 및 이미지 CDR" }],
  ["Data Synthesis (SinhDuLieuTuDong)", { en: "Synthetic Data Generation", fr: "Génération de données synthétiques", de: "Synthetische Datengenerierung", ru: "Синтез обучающих данных", zh: "自动合成训练数据", ja: "合成データ自動生成", ko: "합성 데이터 자동 생성" }],
  ["Kho .vaidb, GraphRAG & RAGAS", { en: ".vaidb Store, GraphRAG & RAGAS", fr: "Base .vaidb, GraphRAG & RAGAS", de: ".vaidb-Speicher, GraphRAG & RAGAS", ru: "Хранилище .vaidb, GraphRAG и RAGAS", zh: ".vaidb 向量库、GraphRAG 与 RAGAS", ja: ".vaidb 知識庫・GraphRAG・RAGAS", ko: ".vaidb 저장소, GraphRAG & RAGAS" }],
  ["Multi-Workspace & Export DPO", { en: "Multi-Workspace & DPO Export", fr: "Multi-Espaces & Export DPO", de: "Multi-Workspace & DPO-Export", ru: "Воркспейсы и экспорт DPO", zh: "多工作区与 DPO 导出", ja: "マルチワークスペース・DPO 出力", ko: "멀티 워크스페이스 및 DPO 내보내기" }],
  ["Huấn luyện Phân tán Multi-Node GPU", { en: "Multi-Node Distributed GPU Training", fr: "Entraînement GPU distribué multi-nœuds", de: "Verteiltes Multi-Node-GPU-Training", ru: "Распределённое обучение Multi-Node GPU", zh: "多节点分布式 GPU 训练", ja: "マルチノード分散 GPU 学習", ko: "멀티노드 분산 GPU 학습" }],
  ["Sinh Kế hoạch Multi-Node", { en: "Generate Multi-Node Plan", fr: "Générer le plan multi-nœuds", de: "Multi-Node-Plan erstellen", ru: "Создать план Multi-Node", zh: "生成多节点训练计划", ja: "マルチノード計画を作成", ko: "멀티노드 계획 생성" }],
  ["Copy Lệnh / Manifest", { en: "Copy Command / Manifest", fr: "Copier Commande / Manifest", de: "Befehl / Manifest kopieren", ru: "Копировать команду / манифест", zh: "复制命令 / Manifest", ja: "コマンド / マニフェストをコピー", ko: "명령어 / 매니페스트 복사" }],

  // Enterprise Admin Subtabs & Key Sections
  ["Bản quyền & Bảo mật", { en: "License & Security", fr: "Licence & Sécurité", de: "Lizenz & Sicherheit", ru: "Лицензия и безопасность", zh: "许可证与安全", ja: "ライセンス・セキュリティ", ko: "라이선스 및 보안" }],
  ["Tài khoản & Bản quyền", { en: "Account & License", fr: "Compte & Licence", de: "Konto & Lizenz", ru: "Аккаунт и лицензия", zh: "账号与许可证", ja: "アカウント・ライセンス", ko: "계정 및 라이선스" }],
  ["Analytics & Chi phí", { en: "Analytics & Cost ROI", fr: "Analytique & Coûts", de: "Analytik & Kosten", ru: "Аналитика и расходы", zh: "流量分析与成本", ja: "分析・コスト ROI", ko: "분석 및 비용 ROI" }],
  ["User & RBAC", { en: "Users & RBAC", fr: "Utilisateurs & RBAC", de: "Benutzer & RBAC", ru: "Пользователи и RBAC", zh: "用户与权限 RBAC", ja: "ユーザー・RBAC", ko: "사용자 및 RBAC" }],
  ["API Keys & Gateway", { en: "API Keys & Gateway", fr: "Clés API & Passerelle", de: "API-Keys & Gateway", ru: "API-ключи и шлюз", zh: "API 密钥与网关", ja: "API キー・ゲートウェイ", ko: "API 키 및 게이트웨이" }],
  ["Multi-Tenant & Audit", { en: "Multi-Tenant & Audit", fr: "Multi-Tenant & Audit", de: "Multi-Tenant & Audit", ru: "Тенанты и аудит", zh: "多租户与审计日志", ja: "マルチテナント・監査", ko: "멀티테넌트 및 감사" }],
  ["Kho tri thức của tôi", { en: "My Knowledge Base", fr: "Ma base de connaissances", de: "Meine Wissensbasis", ru: "Моя база знаний", zh: "我的知识库", ja: "マイ知識ベース", ko: "내 지식베이스" }],
  ["DLP Policy & PII", { en: "DLP Policy & PII", fr: "Politique DLP & PII", de: "DLP-Richtlinie & PII", ru: "Политика DLP и PII", zh: "DLP 策略与隐私脱敏", ja: "DLP ポリシー・PII", ko: "DLP 정책 및 PII" }],
  ["Omnichannel Bots", { en: "Omnichannel Bots", fr: "Bots Omnicanaux", de: "Omnichannel-Bots", ru: "Омниканальные боты", zh: "全渠道机器人", ja: "オムニチャネル Bot", ko: "옴니채널 봇" }],
  ["Giải pháp VN", { en: "Legal & Doc Solutions", fr: "Solutions Juridiques", de: "Rechts- & Dok.-Lösungen", ru: "Юр. и док. решения", zh: "合同法务与文档解析", ja: "法務・文書ソリューション", ko: "법무 및 문서 솔루션" }],
  ["MCP Hub & Vận hành", { en: "MCP Hub & Operations", fr: "MCP Hub & Opérations", de: "MCP Hub & Betrieb", ru: "MCP Hub и эксплуатация", zh: "MCP 中心与运维", ja: "MCP ハブ・運用", ko: "MCP 허브 및 운영" }],
  ["Bản quyền EvoNet-Studio Enterprise", { en: "EvoNet-Studio Enterprise License", fr: "Licence EvoNet-Studio Enterprise", de: "EvoNet-Studio Enterprise-Lizenz", ru: "Лицензия EvoNet-Studio Enterprise", zh: "EvoNet-Studio 企业版许可证", ja: "EvoNet-Studio Enterprise ライセンス", ko: "EvoNet-Studio Enterprise 라이선스" }],
  ["Nâng cấp / Gia hạn", { en: "Upgrade / Renew", fr: "Mettre à niveau / Renouveler", de: "Upgraden / Verlängern", ru: "Продлить / Улучшить", zh: "升级 / 续费", ja: "アップグレード / 更新", ko: "업그레이드 / 갱신" }],
  ["Đồng bộ CRL", { en: "Sync CRL", fr: "Synchro CRL", de: "CRL synchronisieren", ru: "Синхр. CRL", zh: "同步吊销列表 CRL", ja: "CRL 同期", ko: "CRL 동기화" }],
  ["Kiểm tra", { en: "Verify", fr: "Vérifier", de: "Prüfen", ru: "Проверить", zh: "检查", ja: "確認", ko: "확인" }],
  ["Cụm HA Multi-Pod & GPU Scheduler (Tier 2–3)", { en: "HA Multi-Pod Cluster & GPU Scheduler (Tier 2–3)", fr: "Cluster HA Multi-Pod & Ordonnanceur GPU", de: "HA-Multi-Pod-Cluster & GPU-Scheduler", ru: "HA-кластер Multi-Pod и планировщик GPU", zh: "高可用多副本集群与 GPU 调度器", ja: "HA マルチポッドクラスター・GPU スケジューラ", ko: "HA 멀티포드 클러스터 및 GPU 스케줄러" }],
  ["Kiểm tra cụm", { en: "Check Cluster", fr: "Vérifier cluster", de: "Cluster prüfen", ru: "Проверить кластер", zh: "检查集群", ja: "クラスター確認", ko: "클러스터 확인" }],
  ["Quét Ollama / vLLM cục bộ", { en: "Scan Local Ollama / vLLM", fr: "Scanner Ollama / vLLM", de: "Ollama / vLLM scannen", ru: "Найти Ollama / vLLM", zh: "扫描本地 Ollama / vLLM", ja: "ローカル Ollama / vLLM 検出", ko: "로컬 Ollama / vLLM 스캔" }],
  ["Lưu cấu hình Privacy Proxy", { en: "Save Privacy Proxy Config", fr: "Enregistrer Privacy Proxy", de: "Privacy Proxy speichern", ru: "Сохранить Privacy Proxy", zh: "保存隐私代理配置", ja: "Privacy Proxy 設定を保存", ko: "Privacy Proxy 설정 저장" }],
  ["Kiểm tra kết nối Upstream", { en: "Test Upstream Connection", fr: "Tester la connexion", de: "Upstream testen", ru: "Проверить подключение", zh: "测试上游连接", ja: "接続テスト", ko: "연결 테스트" }],
  ["Báo cáo FinOps", { en: "FinOps Report", fr: "Rapport FinOps", de: "FinOps-Bericht", ru: "Отчёт FinOps", zh: "FinOps 成本报告", ja: "FinOps レポート", ko: "FinOps 리포트" }],
  ["Xóa Cache", { en: "Clear Cache", fr: "Vider le cache", de: "Cache leeren", ru: "Очистить кэш", zh: "清空缓存", ja: "キャッシュ削除", ko: "캐시 비우기" }],
  ["Tải bản Backup", { en: "Download Backup", fr: "Télécharger Backup", de: "Backup herunterladen", ru: "Скачать бэкап", zh: "下载备份", ja: "バックアップ取得", ko: "백업 다운로드" }],
  ["Khôi phục Backup", { en: "Restore Backup", fr: "Restaurer Backup", de: "Backup wiederherstellen", ru: "Восстановить бэкап", zh: "恢复备份", ja: "バックアップ復元", ko: "백업 복원" }],
  ["Sao lưu & Khôi phục Toàn bộ Dữ liệu Enterprise (AES-256-GCM / .tar.gz)", { en: "Full Enterprise Backup & Restore (AES-256-GCM .evobak / .tar.gz)", fr: "Sauvegarde & Restauration Enterprise (AES-256-GCM / .tar.gz)", de: "Enterprise Backup & Wiederherstellung (AES-256-GCM / .tar.gz)", ru: "Резервное копирование и восстановление (AES-256-GCM / .tar.gz)", zh: "企业数据加密备份与恢复（AES-256-GCM .evobak / .tar.gz）", ja: "エンタープライズ暗号化バックアップ・復元（AES-256-GCM）", ko: "엔터프라이즈 암호화 백업 및 복원 (AES-256-GCM)" }],
  ["Xác thực 2FA / TOTP", { en: "2FA / TOTP Authentication", fr: "Authentification 2FA / TOTP", de: "2FA / TOTP-Authentifizierung", ru: "2FA / TOTP аутентификация", zh: "2FA / TOTP 双因素认证", ja: "2FA / TOTP 二要素認証", ko: "2FA / TOTP 2단계 인증" }],
  ["Tự kiểm toán Mật mã", { en: "Cryptographic Self-Audit", fr: "Auto-audit cryptographique", de: "Kryptografie-Selbstaudit", ru: "Криптографический самоаудит", zh: "密码学自检审计", ja: "暗号自己監査", ko: "암호화 자체 감사" }],
  ["Kích Hoạt Bản Quyền & Enterprise Runtime", { en: "License Activation & Enterprise Runtime", fr: "Activation de licence & Runtime Enterprise", de: "Lizenzaktivierung & Enterprise Runtime", ru: "Активация лицензии и Enterprise Runtime", zh: "许可证激活与企业运行时安装", ja: "ライセンス認証・Enterprise Runtime", ko: "라이선스 활성화 및 Enterprise 런타임" }],
  ["Nạp license.key (.zip / Offline)", { en: "Load license.key (.zip / Offline)", fr: "Charger license.key (Hors-ligne)", de: "license.key laden (Offline)", ru: "Загрузить license.key (Офлайн)", zh: "导入 license.key（离线）", ja: "license.key 読込（オフライン）", ko: "license.key 불러오기 (오프라인)" }],
  ["Cài Enterprise Runtime (A + B)", { en: "Install Enterprise Runtime (A + B)", fr: "Installer Runtime Enterprise (A + B)", de: "Enterprise Runtime installieren (A + B)", ru: "Установить Enterprise Runtime (A + B)", zh: "安装企业运行时（方案 A + B）", ja: "Enterprise Runtime 導入（A + B）", ko: "Enterprise 런타임 설치 (A + B)" }],

  // Data, Training, RAG, Agents, Deploy Core Headings
  ["Nạp Dữ liệu & Bộ Mẫu Tiếng Việt", { en: "Data Ingestion & Sample Datasets", fr: "Import de données & Jeux d'essai", de: "Datenimport & Beispieldatensätze", ru: "Загрузка данных и примеры датасетов", zh: "数据导入与内置示例数据集", ja: "データ取込・サンプルデータセット", ko: "데이터 가져오기 및 샘플 데이터셋" }],
  ["Lịch sử Phiên bản DVC", { en: "DVC Version History", fr: "Historique des versions DVC", de: "DVC-Versionsverlauf", ru: "История версий DVC", zh: "DVC 数据版本历史", ja: "DVC バージョン履歴", ko: "DVC 버전 기록" }],
  ["Xem trước Dữ liệu", { en: "Dataset Preview", fr: "Aperçu des données", de: "Datenvorschau", ru: "Предпросмотр данных", zh: "数据预览", ja: "データプレビュー", ko: "데이터 미리보기" }],
  ["Sinh Dữ Liệu Huấn Luyện", { en: "Generate Training Data", fr: "Générer des données d'entraînement", de: "Trainingsdaten generieren", ru: "Генерация обучающих данных", zh: "生成训练数据集", ja: "学習データの生成", ko: "학습 데이터 생성" }],
  ["Biểu đồ Loss & Console Huấn luyện (SSE)", { en: "Loss Chart & Training Console (SSE)", fr: "Courbe de perte & Console (SSE)", de: "Loss-Diagramm & Trainingskonsole (SSE)", ru: "График Loss и консоль обучения (SSE)", zh: "Loss 曲线与训练控制台（SSE）", ja: "Loss グラフ・学習コンソール（SSE）", ko: "Loss 차트 및 학습 콘솔 (SSE)" }],
  ["Kết quả Điều phối Remote GPU", { en: "Remote GPU Orchestration Output", fr: "Résultat d'orchestration GPU distant", de: "Remote-GPU-Orchestrierungsergebnis", ru: "Результат оркестрации Remote GPU", zh: "远程 GPU 调度结果", ja: "リモート GPU 実行結果", ko: "원격 GPU 오케스트레이션 결과" }],
  ["Nạp Tài liệu vào KhoTriThucVAIDB (.vaidb)", { en: "Ingest Documents into .vaidb Store", fr: "Importer des documents dans .vaidb", de: "Dokumente in .vaidb importieren", ru: "Загрузка документов в .vaidb", zh: "导入文档至 .vaidb 向量知识库", ja: ".vaidb 知識ベースへ文書を登録", ko: ".vaidb 지식베이스에 문서 등록" }],
  ["Đồ thị Tri thức Thực", { en: "Live Knowledge Graph", fr: "Graphe de connaissances en direct", de: "Live-Wissensgraph", ru: "Живой граф знаний", zh: "实时知识图谱", ja: "ライブ知識グラフ", ko: "실시간 지식 그래프" }],
  ["Truy vấn RAG, Trích dẫn Nguồn & Chấm điểm RAGAS", { en: "RAG Query, Source Citations & RAGAS Eval", fr: "Requête RAG, Citations & Score RAGAS", de: "RAG-Abfrage, Quellen & RAGAS-Bewertung", ru: "RAG-запрос, цитаты и оценка RAGAS", zh: "RAG 检索、来源引用与 RAGAS 评分", ja: "RAG 検索・出典引用・RAGAS 評価", ko: "RAG 질의, 출처 인용 및 RAGAS 평가" }],
  ["Phiên Chat Workspace Bền vững", { en: "Persistent Workspace Chat Sessions", fr: "Sessions Chat Workspace persistantes", de: "Persistente Workspace-Chats", ru: "Постоянные чат-сессии Workspace", zh: "持久化工作区对话会话", ja: "永続ワークスペースチャット", ko: "영구 워크스페이스 채팅 세션" }],
  ["Quản lý Workspace & Xuất DPO", { en: "Workspace Manager & DPO Export", fr: "Gestion Workspace & Export DPO", de: "Workspace-Verwaltung & DPO-Export", ru: "Управление Workspace и экспорт DPO", zh: "工作区管理与 DPO 偏好导出", ja: "ワークスペース管理・DPO 出力", ko: "워크스페이스 관리 및 DPO 내보내기" }],
  ["Thư viện Prompt", { en: "Prompt Library", fr: "Bibliothèque de Prompts", de: "Prompt-Bibliothek", ru: "Библиотека промптов", zh: "提示词模板库", ja: "プロンプトライブラリ", ko: "프롬프트 라이브러리" }],
  ["Thêm Mẫu Prompt Phòng ban mới", { en: "Add Department Prompt Template", fr: "Ajouter un modèle de prompt", de: "Abteilungs-Prompt hinzufügen", ru: "Добавить шаблон промпта отдела", zh: "新增部门提示词模板", ja: "部門プロンプトテンプレートを追加", ko: "부서별 프롬프트 템플릿 추가" }],
  ["Trình Dựng LLMOps Workflow DAG", { en: "LLMOps Workflow DAG Builder", fr: "Constructeur Workflow DAG LLMOps", de: "LLMOps Workflow-DAG-Builder", ru: "Конструктор LLMOps Workflow DAG", zh: "LLMOps 工作流 DAG 编排器", ja: "LLMOps ワークフロー DAG ビルダー", ko: "LLMOps 워크플로우 DAG 빌더" }],
  ["Cổng Kiểm Định Eval Gate 4 Trục", { en: "4-Axis Eval Quality Gate", fr: "Portail qualité Eval Gate 4 axes", de: "4-Achsen Eval Quality Gate", ru: "4-осевой шлюз оценки Eval Gate", zh: "四维质量评测门禁（Eval Gate）", ja: "4軸品質ゲート（Eval Gate）", ko: "4축 품질 검증 게이트 (Eval Gate)" }],
  ["Tường lửa AI", { en: "AI Firewall", fr: "Pare-feu IA", de: "KI-Firewall", ru: "ИИ-фаервол", zh: "AI 安全防火墙", ja: "AI ファイアウォール", ko: "AI 방화벽" }],
  ["Đánh giá Thống kê", { en: "Statistical Evaluation", fr: "Évaluation statistique", de: "Statistische Bewertung", ru: "Статистическая оценка", zh: "统计学评估", ja: "統計的評価", ko: "통계적 평가" }],
  ["Đăng ký & Promote Mô hình", { en: "Register & Promote Model", fr: "Enregistrer & Promouvoir un modèle", de: "Modell registrieren & freigeben", ru: "Регистрация и выпуск модели", zh: "模型注册与版本发布", ja: "モデル登録・プロモート", ko: "모델 등록 및 프로모션" }],
  ["Quản lý LoRA Adapters Cục bộ", { en: "Local LoRA Adapters Manager", fr: "Gestionnaire d'adaptateurs LoRA", de: "Lokale LoRA-Adapter verwalten", ru: "Менеджер локальных LoRA-адаптеров", zh: "本地 LoRA 适配器管理", ja: "ローカル LoRA アダプター管理", ko: "로컬 LoRA 어댑터 관리" }],
  ["Quét Trực tiếp Sleeper Backdoor / Trojan / Khử độc Ảnh CDR", { en: "Live Sleeper Backdoor / Trojan Scan & Image CDR", fr: "Scan Backdoor / Trojan & CDR Image", de: "Backdoor-/Trojaner-Scan & Bild-CDR", ru: "Сканирование бэкдоров / троянов и CDR", zh: "实时后门/木马检测与图像 CDR 消毒", ja: "バックドア・トロイの木馬検査 / 画像 CDR", ko: "백도어/트로이목마 스캔 및 이미지 CDR" }],
  ["Huấn luyện Agent Function-Calling / Tool-Use", { en: "Agent Function-Calling / Tool-Use Training", fr: "Entraînement Function-Calling / Outils", de: "Agent Function-Calling / Tool-Use Training", ru: "Обучение Function-Calling / Tool-Use", zh: "智能体函数调用 / 工具使用训练", ja: "エージェント Function-Calling 学習", ko: "에이전트 Function-Calling / 도구 학습" }],

  // Overview KPIs, Job Console & 8-Point Doctor Cards (Full Coverage)
  ["đang sử dụng", { en: "in use", fr: "utilisé", de: "belegt", ru: "используется", zh: "已使用", ja: "使用中", ko: "사용 중" }],
  ["Điện:", { en: "Power:", fr: "Énergie :", de: "Strom:", ru: "Питание:", zh: "能耗：", ja: "電力:", ko: "전력:" }],
  ["lưu ý", { en: "warning(s)", fr: "avertissement(s)", de: "Hinweis(e)", ru: "предупрежд.", zh: "项注意", ja: "件の注意", ko: "건 주의" }],
  ["Chọn một Job ở bảng trên để xem log trực tiếp...", { en: "Select a job in the table above to stream live logs...", fr: "Sélectionnez une tâche ci-dessus pour voir les journaux en direct...", de: "Wählen Sie oben einen Job aus, um Live-Logs anzuzeigen...", ru: "Выберите задачу в таблице выше для просмотра логов...", zh: "在上方列表中选择任务以查看实时日志...", ja: "上の表からジョブを選択するとライブログが表示されます...", ko: "위 표에서 작업을 선택하면 실시간 로그가 표시됩니다..." }],
  ["Python & Hệ điều hành", { en: "Python & Operating System", fr: "Python & Système d'exploitation", de: "Python & Betriebssystem", ru: "Python и ОС", zh: "Python 与操作系统", ja: "Python・OS 環境", ko: "Python 및 운영체제" }],
  ["Phần cứng & Bộ nhớ RAM/VRAM", { en: "Hardware & RAM/VRAM Memory", fr: "Matériel & Mémoire RAM/VRAM", de: "Hardware & RAM/VRAM", ru: "Оборудование и RAM/VRAM", zh: "硬件与内存 / 显存", ja: "ハードウェア・RAM/VRAM", ko: "하드웨어 및 RAM/VRAM" }],
  ["Thư viện lõi & Tùy chọn AI", { en: "Core & Optional AI Libraries", fr: "Bibliothèques cœur & IA", de: "Kern- & KI-Bibliotheken", ru: "Ядро и библиотеки ИИ", zh: "核心与可选 AI 库", ja: "コア・オプション AI ライブラリ", ko: "핵심 및 선택 AI 라이브러리" }],
  ["Thư viện lõi bắt buộc", { en: "Required Core Libraries", fr: "Bibliothèques requises", de: "Erforderliche Bibliotheken", ru: "Обязательные библиотеки", zh: "必需核心依赖库", ja: "必須コアライブラリ", ko: "필수 핵심 라이브러리" }],
  ["Ổ đĩa & Quyền ghi dữ liệu", { en: "Disk & Data Write Permissions", fr: "Disque & Droits d'écriture", de: "Speicher & Schreibrechte", ru: "Диск и права записи", zh: "磁盘与写入权限", ja: "ディスク・書込権限", ko: "디스크 및 쓰기 권한" }],
  ["SecretVault AES-256-GCM & Khóa gốc", { en: "SecretVault AES-256-GCM & Master Key", fr: "SecretVault AES-256-GCM & Clé maître", de: "SecretVault AES-256-GCM & Hauptschlüssel", ru: "SecretVault AES-256-GCM и мастер-ключ", zh: "SecretVault AES-256-GCM 主密钥", ja: "SecretVault AES-256-GCM マスター鍵", ko: "SecretVault AES-256-GCM 마스터 키" }],
  ["SQLite WAL & Khóa ngoại", { en: "SQLite WAL & Foreign Keys", fr: "SQLite WAL & Clés étrangères", de: "SQLite WAL & Fremdschlüssel", ru: "SQLite WAL и внешние ключи", zh: "SQLite WAL 与外键支持", ja: "SQLite WAL・外部キー", ko: "SQLite WAL 및 외래 키" }],
  ["LLM cục bộ (Ollama / LM Studio / vLLM)", { en: "Local LLMs (Ollama / LM Studio / vLLM)", fr: "LLM locaux (Ollama / LM Studio / vLLM)", de: "Lokale LLMs (Ollama / LM Studio / vLLM)", ru: "Локальные LLM (Ollama / LM Studio / vLLM)", zh: "本地 LLM（Ollama / LM Studio / vLLM）", ja: "ローカル LLM（Ollama / LM Studio / vLLM）", ko: "로컬 LLM (Ollama / LM Studio / vLLM)" }],
  ["Kết nối EvoNet Portal & CRL", { en: "EvoNet Portal & CRL Connectivity", fr: "Connexion EvoNet Portal & CRL", de: "EvoNet Portal & CRL-Verbindung", ru: "Подключение EvoNet Portal и CRL", zh: "EvoNet Portal 与 CRL 连通性", ja: "EvoNet Portal・CRL 接続", ko: "EvoNet Portal 및 CRL 연결" }],
  ["RAM trống", { en: "Free RAM", fr: "RAM libre", de: "Freier RAM", ru: "Свободно RAM", zh: "可用内存", ja: "空き RAM", ko: "여유 RAM" }],
  ["Nên bật EVONET_LOW_MEMORY=true để giảm mức tiêu thụ RAM cache và giới hạn job chạy đồng thời.", { en: "Enable EVONET_LOW_MEMORY=true to reduce RAM cache usage and cap concurrent jobs.", fr: "Activez EVONET_LOW_MEMORY=true pour réduire le cache RAM et limiter les tâches simultanées.", de: "Aktivieren Sie EVONET_LOW_MEMORY=true für geringeren RAM-Verbrauch und Job-Limits.", ru: "Включите EVONET_LOW_MEMORY=true для снижения кэша RAM и ограничения параллельных задач.", zh: "建议开启 EVONET_LOW_MEMORY=true 以降低内存缓存占用并限制并发任务数。", ja: "RAM キャッシュ削減と同時ジョブ制限のため EVONET_LOW_MEMORY=true の有効化を推奨します。", ko: "RAM 캐시 사용을 줄이고 동시 작업을 제한하려면 EVONET_LOW_MEMORY=true를 활성화하세요." }],
  ["Đủ 100% thư viện lõi", { en: "100% core libraries installed", fr: "100 % des bibliothèques cœur présentes", de: "100 % Kernbibliotheken installiert", ru: "100% базовых библиотек установлено", zh: "核心依赖库已 100% 就绪", ja: "コアライブラリ 100% 導入済み", ko: "핵심 라이브러리 100% 설치됨" }],
  ["Chưa cài tùy chọn:", { en: "Optional not installed:", fr: "Optionnels non installés :", de: "Optional nicht installiert:", ru: "Опционально не установлено:", zh: "未安装可选项：", ja: "未導入オプション:", ko: "선택 패키지 미설치:" }],
  ["Tùy chọn:", { en: "Optional:", fr: "Optionnel :", de: "Optional:", ru: "Опционально:", zh: "可选安装：", ja: "オプション:", ko: "선택 사항:" }],
  ["embedding ngữ nghĩa", { en: "semantic embeddings", fr: "embeddings sémantiques", de: "semantische Embeddings", ru: "семантические эмбеддинги", zh: "语义向量嵌入", ja: "セマンティック埋め込み", ko: "의미 임베딩" }],
  ["Ghi tốt vào data/ & outputs/ • Dung lượng trống:", { en: "Writable data/ & outputs/ • Free space:", fr: "Écriture OK dans data/ & outputs/ • Espace libre :", de: "Schreibbar in data/ & outputs/ • Frei:", ru: "Запись в data/ и outputs/ OK • Свободно:", zh: "data/ 与 outputs/ 可写 • 剩余空间：", ja: "data/・outputs/ 書込可 • 空き容量:", ko: "data/ 및 outputs/ 쓰기 정상 • 남은 용량:" }],
  ["AES-256-GCM hoạt động tốt • Nguồn khóa:", { en: "AES-256-GCM healthy • Key source:", fr: "AES-256-GCM actif • Source clé :", de: "AES-256-GCM aktiv • Schlüsselquelle:", ru: "AES-256-GCM исправен • Источник ключа:", zh: "AES-256-GCM 运行正常 • 密钥来源：", ja: "AES-256-GCM 正常稼働 • 鍵ソース:", ko: "AES-256-GCM 정상 작동 • 키 소스:" }],
  ["hỗ trợ WAL", { en: "supports WAL", fr: "supporte WAL", de: "unterstützt WAL", ru: "поддерживает WAL", zh: "支持 WAL", ja: "WAL 対応", ko: "WAL 지원" }],
  ["Chưa thấy Ollama (11434), LM Studio (1234) hay vLLM (8000) đang chạy.", { en: "No running Ollama (11434), LM Studio (1234), or vLLM (8000) detected.", fr: "Aucun serveur Ollama (11434), LM Studio (1234) ou vLLM (8000) détecté.", de: "Kein laufendes Ollama (11434), LM Studio (1234) oder vLLM (8000) erkannt.", ru: "Не обнаружены запущенные Ollama (11434), LM Studio (1234) или vLLM (8000).", zh: "未检测到运行中的 Ollama (11434)、LM Studio (1234) 或 vLLM (8000)。", ja: "起動中の Ollama (11434)・LM Studio (1234)・vLLM (8000) が見つかりません。", ko: "실행 중인 Ollama (11434), LM Studio (1234) 또는 vLLM (8000)이 감지되지 않았습니다." }],
  ["Gợi ý cài Ollama và chạy:", { en: "Tip: install Ollama and run:", fr: "Conseil : installez Ollama et lancez :", de: "Tipp: Ollama installieren und ausführen:", ru: "Совет: установите Ollama и выполните:", zh: "建议安装 Ollama 并运行：", ja: "ヒント: Ollama を入れて実行:", ko: "팁: Ollama 설치 후 실행:" }],
  ["hoặc dùng Privacy Proxy nối Gemini/OpenAI", { en: "or route via Privacy Proxy to Gemini/OpenAI", fr: "ou utilisez Privacy Proxy vers Gemini/OpenAI", de: "oder per Privacy Proxy zu Gemini/OpenAI", ru: "или используйте Privacy Proxy к Gemini/OpenAI", zh: "或通过 Privacy Proxy 连接 Gemini/OpenAI", ja: "または Privacy Proxy 経由で Gemini/OpenAI へ接続", ko: "또는 Privacy Proxy로 Gemini/OpenAI 연결" }],
  ["Đang chạy chế độ Offline / Air-Gapped (bỏ qua kiểm tra mạng ra ngoài).", { en: "Running in Offline / Air-Gapped mode (external network checks skipped).", fr: "Mode Hors-ligne / Air-Gapped actif (vérifications réseau ignorées).", de: "Offline-/Air-Gapped-Modus aktiv (Netzwerkprüfungen übersprungen).", ru: "Автономный / Air-Gapped режим (внешние сетевые проверки пропущены).", zh: "当前为离线 / 物理隔离模式（已跳过外网检查）。", ja: "オフライン / エアギャップモードで稼働中（外部通信チェック省略）。", ko: "오프라인 / 에어갭 모드로 실행 중 (외부 네트워크 점검 생략)." }],
  ["Kết nối tốt tới", { en: "Connected cleanly to", fr: "Connexion réussie à", de: "Erfolgreich verbunden mit", ru: "Успешное подключение к", zh: "已正常连接至", ja: "正常接続:", ko: "정상 연결됨:" }],
  [" trên Linux", { en: " on Linux", fr: " sur Linux", de: " auf Linux", ru: " на Linux", zh: " (Linux)", ja: " (Linux)", ko: " (Linux)" }],
  [" trên Windows", { en: " on Windows", fr: " sur Windows", de: " auf Windows", ru: " на Windows", zh: " (Windows)", ja: " (Windows)", ko: " (Windows)" }],
  [" trên Darwin", { en: " on macOS", fr: " sur macOS", de: " auf macOS", ru: " на macOS", zh: " (macOS)", ja: " (macOS)", ko: " (macOS)" }],

  // Chat & Edge Inference (Full Coverage)
  ["Lịch sử Chat", { en: "Chat History", fr: "Historique du Chat", de: "Chat-Verlauf", ru: "История чатов", zh: "对话历史", ja: "チャット履歴", ko: "채팅 기록" }],
  ["➕ Mới", { en: "➕ New", fr: "➕ Nouveau", de: "➕ Neu", ru: "➕ Новый", zh: "➕ 新建", ja: "➕ 新規", ko: "➕ 새 대화" }],
  ["Chưa có cuộc trò chuyện lưu trữ. Gửi tin nhắn hoặc bấm ➕ Mới.", { en: "No saved conversations yet. Send a message or click ➕ New.", fr: "Aucune conversation enregistrée. Envoyez un message ou cliquez sur ➕ Nouveau.", de: "Noch keine gespeicherten Chats. Senden Sie eine Nachricht oder klicken Sie ➕ Neu.", ru: "Сохранённых диалогов пока нет. Отправьте сообщение или нажмите ➕ Новый.", zh: "暂无保存的对话。发送消息或点击 ➕ 新建。", ja: "保存された会話はまだありません。メッセージを送信するか ➕ 新規を押してください。", ko: "저장된 대화가 없습니다. 메시지를 보내거나 ➕ 새 대화를 클릭하세요." }],
  ["Chưa có cuộc trò chuyện lưu trữ. Gửi tin nhắn hoặc bấm", { en: "No saved conversations yet. Send a message or click", fr: "Aucune conversation enregistrée. Envoyez un message ou cliquez sur", de: "Noch keine gespeicherten Chats. Senden Sie eine Nachricht oder klicken Sie", ru: "Сохранённых диалогов пока нет. Отправьте сообщение или нажмите", zh: "暂无保存的对话。发送消息或点击", ja: "保存された会話はまだありません。メッセージを送信するか押してください:", ko: "저장된 대화가 없습니다. 메시지를 보내거나 클릭하세요:" }],
  ["Trò chuyện AI & Suy luận (Streaming • Markdown • RAG)", { en: "AI Chat & Inference (Streaming • Markdown • RAG)", fr: "Chat IA & Inférence (Streaming • Markdown • RAG)", de: "KI-Chat & Inferenz (Streaming • Markdown • RAG)", ru: "ИИ-Чат и инференс (Streaming • Markdown • RAG)", zh: "AI 对话与推理（流式输出 • Markdown • RAG）", ja: "AI チャット・推論（ストリーミング・Markdown・RAG）", ko: "AI 채팅 및 추론 (스트리밍 • Markdown • RAG)" }],
  ["Đang dùng:", { en: "Active:", fr: "Actif :", de: "Aktiv:", ru: "Активно:", zh: "当前使用：", ja: "使用中:", ko: "사용 중:" }],
  ["Base URL (tùy chọn)", { en: "Base URL (optional)", fr: "URL de base (optionnel)", de: "Basis-URL (optional)", ru: "Base URL (необязательно)", zh: "Base URL（可选）", ja: "Base URL（任意）", ko: "Base URL (선택)" }],
  ["API Key (lưu an toàn)", { en: "API Key (encrypted)", fr: "Clé API (sécurisée)", de: "API-Key (gesichert)", ru: "API-ключ (защищён)", zh: "API 密钥（加密保存）", ja: "API キー（安全保存）", ko: "API 키 (안전 저장)" }],
  ["Để trống nếu đã lưu...", { en: "Leave blank if already saved...", fr: "Laisser vide si déjà enregistré...", de: "Leer lassen, falls gespeichert...", ru: "Оставьте пустым, если сохранено...", zh: "如已保存请留空...", ja: "保存済みの場合は空欄...", ko: "이미 저장된 경우 비워두세요..." }],
  ["Lưu & Kết nối", { en: "Save & Connect", fr: "Enregistrer & Connecter", de: "Speichern & Verbinden", ru: "Сохранить и подключить", zh: "保存并连接", ja: "保存して接続", ko: "저장 및 연결" }],
  ["RAG Chung", { en: "Global RAG", fr: "RAG Global", de: "Globales RAG", ru: "Общий RAG", zh: "全局 RAG", ja: "共通 RAG", ko: "공통 RAG" }],
  ["-- Không dùng Tenant RAG --", { en: "-- No Tenant RAG --", fr: "-- Sans RAG Tenant --", de: "-- Kein Tenant-RAG --", ru: "-- Без Tenant RAG --", zh: "-- 不使用租户 RAG --", ja: "-- テナント RAG なし --", ko: "-- 테넌트 RAG 미사용 --" }],
  ["Áp dụng cho mọi câu trả lời trong phiên", { en: "Applied to every reply in this session", fr: "Appliqué à chaque réponse de la session", de: "Gilt für jede Antwort dieser Sitzung", ru: "Применяется ко всем ответам сессии", zh: "应用于本会话的全部回复", ja: "このセッションの全応答に適用", ko: "이 세션의 모든 응답에 적용" }],
  ["Lưu tham số", { en: "Save Parameters", fr: "Enregistrer", de: "Parameter speichern", ru: "Сохранить параметры", zh: "保存参数", ja: "パラメータ保存", ko: "매개변수 저장" }],
  ["Xin chào! Hãy nhập câu hỏi để trò chuyện trực tiếp với SSE Streaming, hỗ trợ Markdown, Copy Code & Trích dẫn nguồn RAG.", { en: "Hello! Type a question to chat live with SSE Streaming, Markdown rendering, Copy Code & RAG source citations.", fr: "Bonjour ! Posez une question pour discuter en direct avec SSE Streaming, Markdown, Copy Code & citations RAG.", de: "Hallo! Stellen Sie eine Frage für Live-Streaming, Markdown, Code-Kopie & RAG-Quellenangaben.", ru: "Здравствуйте! Введите вопрос для живого SSE-стриминга с поддержкой Markdown, копирования кода и цитат RAG.", zh: "你好！请输入问题以开启 SSE 流式对话，支持 Markdown、一键复制代码及 RAG 来源引用。", ja: "こんにちは！質問を入力すると SSE ストリーミング、Markdown、コードコピー、RAG 出典引用付きで応答します。", ko: "안녕하세요! 질문을 입력하면 SSE 스트리밍, Markdown, 코드 복사 및 RAG 출처 인용과 함께 대화할 수 있습니다." }],
  ["Nhập tin nhắn (Enter để gửi, Shift+Enter xuống dòng)...", { en: "Type a message (Enter to send, Shift+Enter for new line)...", fr: "Écrivez un message (Entrée pour envoyer, Maj+Entrée nouvelle ligne)...", de: "Nachricht eingeben (Enter senden, Shift+Enter Zeilenumbruch)...", ru: "Введите сообщение (Enter — отправить, Shift+Enter — перенос)...", zh: "输入消息（Enter 发送，Shift+Enter 换行）...", ja: "メッセージを入力（Enter で送信、Shift+Enter で改行）...", ko: "메시지 입력 (Enter 전송, Shift+Enter 줄바꿈)..." }],
  ["🚀 Gửi", { en: "🚀 Send", fr: "🚀 Envoyer", de: "🚀 Senden", ru: "🚀 Отправить", zh: "🚀 发送", ja: "🚀 送信", ko: "🚀 전송" }],
  ["VD: http://localhost:11434", { en: "e.g. http://localhost:11434", fr: "ex. http://localhost:11434", de: "z.B. http://localhost:11434", ru: "напр. http://localhost:11434", zh: "例如 http://localhost:11434", ja: "例: http://localhost:11434", ko: "예: http://localhost:11434" }],

  // AI Model Runner & Playground View (v2.10 — Full 8-Language Coverage)
  ["Trạm Chạy Model AI (Model Runner)", { en: "AI Model Runner Hub", fr: "Station d'Exécution IA (Model Runner)", de: "KI-Modell-Runner-Zentrale", ru: "Станция запуска ИИ-моделей", zh: "AI 模型运行中心（Model Runner）", ja: "AI モデル実行ハブ（Model Runner）", ko: "AI 모델 실행 허브 (Model Runner)" }],
  ["Đang nạp:", { en: "Loaded:", fr: "Chargé :", de: "Geladen:", ru: "Загружено:", zh: "已加载：", ja: "ロード済:", ko: "로드됨:" }],
  ["Đang kiểm tra năng lực chạy cục bộ...", { en: "Checking local runtime capabilities...", fr: "Vérification des capacités locales...", de: "Prüfe lokale Laufzeitfunktionen...", ru: "Проверка локальных возможностей...", zh: "正在检测本地推理环境...", ja: "ローカル実行環境を確認中...", ko: "로컬 실행 환경 확인 중..." }],
  ["Quét lại Model", { en: "Rescan Models", fr: "Actualiser modèles", de: "Modelle neu scannen", ru: "Обновить модели", zh: "重新扫描模型", ja: "モデル再スキャン", ko: "모델 다시 스캔" }],
  ["Gỡ Model khỏi RAM/VRAM", { en: "Unload from RAM/VRAM", fr: "Décharger RAM/VRAM", de: "Aus RAM/VRAM entladen", ru: "Выгрузить из RAM/VRAM", zh: "从内存/显存卸载", ja: "RAM/VRAM から解放", ko: "RAM/VRAM에서 언로드" }],
  ["Mở Chat Đa phiên", { en: "Open Multi-Session Chat", fr: "Ouvrir Chat multi-sessions", de: "Multi-Session-Chat öffnen", ru: "Открыть многосессионный чат", zh: "打开多会话聊天", ja: "マルチセッションチャットを開く", ko: "다중 세션 채팅 열기" }],
  ["Tìm Qwen3, Gemma 3, Llama 4, DeepSeek-R1, Phi-4, Mistral...", { en: "Search Qwen3, Gemma 3, Llama 4, DeepSeek-R1, Phi-4, Mistral...", fr: "Rechercher Qwen3, Gemma 3, Llama 4, DeepSeek-R1, Phi-4, Mistral...", de: "Qwen3, Gemma 3, Llama 4, DeepSeek-R1, Phi-4, Mistral suchen...", ru: "Поиск Qwen3, Gemma 3, Llama 4, DeepSeek-R1, Phi-4, Mistral...", zh: "搜索 Qwen3、Gemma 3、Llama 4、DeepSeek-R1、Phi-4、Mistral...", ja: "Qwen3, Gemma 3, Llama 4, DeepSeek-R1, Phi-4, Mistral を検索...", ko: "Qwen3, Gemma 3, Llama 4, DeepSeek-R1, Phi-4, Mistral 검색..." }],
  ["Tất cả (2025–2026)", { en: "All (2025–2026)", fr: "Tous (2025–2026)", de: "Alle (2025–2026)", ru: "Все (2025–2026)", zh: "全部 (2025–2026)", ja: "すべて (2025–2026)", ko: "전체 (2025–2026)" }],
  ["Hugging Face Model ID (hoặc tự nhập Repo ID)", { en: "Hugging Face Model ID (or custom Repo ID)", fr: "ID Modèle Hugging Face (ou Repo personnalisé)", de: "Hugging Face Modell-ID (oder eigene Repo-ID)", ru: "Hugging Face Model ID (или свой Repo ID)", zh: "Hugging Face 模型 ID（或手动输入 Repo ID）", ja: "Hugging Face モデル ID（任意 Repo ID 可）", ko: "Hugging Face 모델 ID (또는 직접 Repo ID 입력)" }],
  ["Lượng tử hóa (Quantization)", { en: "Quantization", fr: "Quantification", de: "Quantisierung", ru: "Квантование", zh: "量化精度（Quantization）", ja: "量子化（Quantization）", ko: "양자화 (Quantization)" }],
  ["Ghép thêm LoRA Adapter (tùy chọn)", { en: "Attach LoRA Adapter (optional)", fr: "Attacher un LoRA (optionnel)", de: "LoRA-Adapter anhängen (optional)", ru: "Подключить LoRA-адаптер (опц.)", zh: "挂载 LoRA 适配器（可选）", ja: "LoRA アダプターを適用（任意）", ko: "LoRA 어댑터 결합 (선택)" }],
  ["-- Không ghép LoRA (Chạy Base) --", { en: "-- No LoRA (Run Base Model) --", fr: "-- Sans LoRA (Modèle Base) --", de: "-- Ohne LoRA (Basismodell) --", ru: "-- Без LoRA (Базовая модель) --", zh: "-- 不挂载 LoRA（纯基座模型） --", ja: "-- LoRA なし（ベース実行） --", ko: "-- LoRA 미적용 (베이스 모델) --" }],
  ["Hugging Face Token (tùy chọn cho Llama 4 / Gemma 3)", { en: "Hugging Face Token (optional for Llama 4 / Gemma 3)", fr: "Jeton Hugging Face (optionnel pour Llama 4 / Gemma 3)", de: "Hugging Face Token (optional für Llama 4 / Gemma 3)", ru: "Токен Hugging Face (для Llama 4 / Gemma 3)", zh: "Hugging Face Token（Llama 4 / Gemma 3 等受限模型可选）", ja: "Hugging Face トークン（Llama 4 / Gemma 3 用・任意）", ko: "Hugging Face 토큰 (Llama 4 / Gemma 3 등 선택)" }],
  ["Nạp & Chạy Model Hugging Face", { en: "Load & Run Hugging Face Model", fr: "Charger & Lancer Modèle HF", de: "Hugging Face Modell laden & starten", ru: "Загрузить и запустить HF-модель", zh: "加载并运行 Hugging Face 模型", ja: "Hugging Face モデルを読込・実行", ko: "Hugging Face 모델 로드 및 실행" }],
  ["LoRA / DoRA Adapters đã huấn luyện", { en: "Trained LoRA / DoRA Adapters", fr: "Adaptateurs LoRA / DoRA entraînés", de: "Trainierte LoRA- / DoRA-Adapter", ru: "Обученные LoRA / DoRA адаптеры", zh: "已训练的 LoRA / DoRA 适配器", ja: "学習済み LoRA / DoRA アダプター", ko: "학습된 LoRA / DoRA 어댑터" }],
  ["Nạp thủ công Checkpoint / LoRA bất kỳ", { en: "Manually Load Any Checkpoint / LoRA", fr: "Charger manuellement Checkpoint / LoRA", de: "Checkpoint / LoRA manuell laden", ru: "Ручная загрузка Checkpoint / LoRA", zh: "手动加载任意 Checkpoint / LoRA", ja: "Checkpoint / LoRA を手動ロード", ko: "임의의 체크포인트 / LoRA 수동 로드" }],
  ["Đường dẫn Model hoặc Base Model ID", { en: "Model Path or Base Model ID", fr: "Chemin du modèle ou ID Base", de: "Modellpfad oder Basis-ID", ru: "Путь к модели или Base ID", zh: "模型路径或基座模型 ID", ja: "モデルパスまたはベース ID", ko: "모델 경로 또는 베이스 모델 ID" }],
  ["Đường dẫn LoRA Adapter (để trống nếu là full/GGUF model)", { en: "LoRA Adapter Path (blank for full/GGUF model)", fr: "Chemin LoRA (vide pour modèle complet/GGUF)", de: "LoRA-Pfad (leer für Voll-/GGUF-Modell)", ru: "Путь LoRA (пусто для полной/GGUF модели)", zh: "LoRA 适配器路径（完整/GGUF 模型留空）", ja: "LoRA パス（フル/GGUF モデルは空欄）", ko: "LoRA 경로 (풀/GGUF 모델은 비워둠)" }],
  ["Nạp & Chạy ngay", { en: "Load & Run Now", fr: "Charger & Lancer", de: "Jetzt laden & starten", ru: "Загрузить и запустить", zh: "立即加载运行", ja: "今すぐ読込・実行", ko: "지금 로드 및 실행" }],
  ["Đi tới Huấn luyện", { en: "Go to Training", fr: "Aller à l'Entraînement", de: "Zum Training", ru: "Перейти к обучению", zh: "前往模型训练", ja: "学習画面へ", ko: "학습으로 이동" }],
  ["Chạy LoRA này", { en: "Run This LoRA", fr: "Lancer ce LoRA", de: "Dieses LoRA starten", ru: "Запустить LoRA", zh: "运行此 LoRA", ja: "この LoRA を実行", ko: "이 LoRA 실행" }],
  ["Nạp & Chạy", { en: "Load & Run", fr: "Charger & Lancer", de: "Laden & Starten", ru: "Загрузить", zh: "加载运行", ja: "読込・実行", ko: "로드 및 실행" }],
  ["Chạy ngay không cần GPU (Edge Zero-GPU)", { en: "Run Instantly Without GPU (Edge Zero-GPU)", fr: "Exécuter sans GPU (Edge Zero-GPU)", de: "Sofort ohne GPU starten (Edge Zero-GPU)", ru: "Запуск без GPU (Edge Zero-GPU)", zh: "零显卡即时运行（Edge Zero-GPU）", ja: "GPU 不要で即実行（Edge Zero-GPU）", ko: "GPU 없이 즉시 실행 (Edge Zero-GPU)" }],
  ["Dùng Edge Default", { en: "Use Edge Default", fr: "Utiliser Edge Default", de: "Edge Default nutzen", ru: "Использовать Edge", zh: "使用 Edge 默认引擎", ja: "Edge Default を使用", ko: "Edge 기본 엔진 사용" }],
  ["Hoạt động 100% Offline trên mọi laptop, hỗ trợ kết hợp RAG .vaidb tức thì.", { en: "Works 100% Offline on any laptop with instant .vaidb RAG integration.", fr: "Fonctionne 100 % hors-ligne sur tout ordinateur avec RAG .vaidb.", de: "Läuft 100 % offline auf jedem Laptop mit sofortigem .vaidb-RAG.", ru: "Работает 100% офлайн на любом ноутбуке с поддержкой RAG .vaidb.", zh: "在任意笔记本上 100% 离线运行，并即时结合 .vaidb 知识库检索。", ja: "あらゆるノート PC で 100% オフライン動作、.vaidb RAG に即対応。", ko: "모든 노트북에서 100% 오프라인 동작하며 .vaidb RAG를 즉시 지원합니다." }],
  ["Máy chủ cục bộ đang chạy (Ollama / LM Studio / vLLM)", { en: "Running Local Servers (Ollama / LM Studio / vLLM)", fr: "Serveurs locaux actifs (Ollama / LM Studio / vLLM)", de: "Laufende lokale Server (Ollama / LM Studio / vLLM)", ru: "Локальные серверы (Ollama / LM Studio / vLLM)", zh: "正在运行的本地服务（Ollama / LM Studio / vLLM）", ja: "稼働中のローカルサーバー（Ollama / LM Studio / vLLM）", ko: "실행 중인 로컬 서버 (Ollama / LM Studio / vLLM)" }],
  ["Quét ngay", { en: "Scan Now", fr: "Scanner", de: "Jetzt scannen", ru: "Сканировать", zh: "立即扫描", ja: "今すぐスキャン", ko: "지금 스캔" }],
  ["Gợi ý Ollama 2025–2026 mới nhất", { en: "Latest 2025–2026 Ollama Models", fr: "Derniers modèles Ollama 2025–2026", de: "Neueste Ollama-Modelle 2025–2026", ru: "Новейшие модели Ollama 2025–2026", zh: "最新 2025–2026 Ollama 推荐模型", ja: "最新 2025–2026 Ollama モデル", ko: "최신 2025–2026 Ollama 추천 모델" }],
  ["Kết nối Ollama", { en: "Connect Ollama", fr: "Connecter Ollama", de: "Ollama verbinden", ru: "Подключить Ollama", zh: "连接 Ollama", ja: "Ollama 接続", ko: "Ollama 연결" }],
  ["Copy lệnh pull", { en: "Copy pull cmd", fr: "Copier pull", de: "Pull kopieren", ru: "Копировать pull", zh: "复制 pull 命令", ja: "pull をコピー", ko: "pull 명령 복사" }],
  ["Kết nối & Chạy Cloud Model", { en: "Connect & Run Cloud Model", fr: "Connecter & Lancer Modèle Cloud", de: "Cloud-Modell verbinden & starten", ru: "Подключить Cloud-модель", zh: "连接并运行云端模型", ja: "クラウドモデルを接続・実行", ko: "클라우드 모델 연결 및 실행" }],
  ["Suy luận & Kiểm thử Trực tiếp (Streaming Playground)", { en: "Live Inference & Model Playground (Streaming)", fr: "Inférence & Test en Direct (Playground Streaming)", de: "Live-Inferenz & Modell-Playground (Streaming)", ru: "Живой инференс и тестирование (Streaming)", zh: "实时推理与演练场（Streaming Playground）", ja: "ライブ推論 & プレイグラウンド（ストリーミング）", ko: "실시간 추론 및 테스트 (스트리밍 플레이그라운드)" }],
  ["Xóa hội thoại", { en: "Clear Chat", fr: "Effacer", de: "Leeren", ru: "Очистить", zh: "清空对话", ja: "履歴クリア", ko: "대화 지우기" }],
  ["Trợ lý đa năng", { en: "General Assistant", fr: "Assistant général", de: "Allround-Assistent", ru: "Универсальный", zh: "全能助手", ja: "汎用アシスタント", ko: "범용 어시스턴트" }],
  ["Lập trình viên", { en: "Software Engineer", fr: "Développeur", de: "Entwickler", ru: "Программист", zh: "编程专家", ja: "エンジニア", ko: "개발자" }],
  ["Suy luận sâu", { en: "Deep Reasoning", fr: "Raisonnement", de: "Tiefes Denken", ru: "Глубокая логика", zh: "深度推理", ja: "深い推論", ko: "심층 추론" }],
  ["Dịch thuật", { en: "Translator", fr: "Traducteur", de: "Übersetzer", ru: "Переводчик", zh: "专业翻译", ja: "翻訳", ko: "번역가" }],
  ["Tóm tắt", { en: "Summarizer", fr: "Résumé", de: "Zusammenfassung", ru: "Резюме", zh: "内容摘要", ja: "要約", ko: "요약" }],
  ["Hỏi đáp RAG", { en: "RAG Q&A", fr: "Questions RAG", de: "RAG-Fragen", ru: "Вопросы RAG", zh: "RAG 知识问答", ja: "RAG 質問応答", ko: "RAG 질의응답" }],
  ["System Prompt & Tham số Sinh văn bản (Temperature, Top-P, Max Tokens)", { en: "System Prompt & Generation Parameters (Temperature, Top-P, Max Tokens)", fr: "System Prompt & Paramètres (Température, Top-P, Max Tokens)", de: "System-Prompt & Generierungsparameter (Temperature, Top-P, Max Tokens)", ru: "System Prompt и параметры генерации (Temperature, Top-P, Max Tokens)", zh: "系统提示词与生成参数（Temperature、Top-P、Max Tokens）", ja: "System Prompt・生成パラメータ（Temperature / Top-P / Max Tokens）", ko: "System Prompt 및 생성 매개변수 (Temperature, Top-P, Max Tokens)" }],
  ["Bật RAG Kho tri thức .vaidb", { en: "Enable .vaidb RAG Knowledge Base", fr: "Activer RAG .vaidb", de: ".vaidb RAG aktivieren", ru: "Включить RAG .vaidb", zh: "启用 .vaidb 知识库检索", ja: ".vaidb RAG を有効化", ko: ".vaidb RAG 지식베이스 사용" }],
  ["Bật Bộ nhớ dài hạn MemGPT", { en: "Enable MemGPT Long-Term Memory", fr: "Activer mémoire MemGPT", de: "MemGPT-Speicher aktivieren", ru: "Включить память MemGPT", zh: "启用 MemGPT 长时记忆", ja: "MemGPT 長期記憶を有効化", ko: "MemGPT 장기 기억 사용" }],
  ["Đo tốc độ tokens/sec", { en: "Show tokens/sec speed", fr: "Afficher tokens/sec", de: "Tokens/Sek. anzeigen", ru: "Скорость tokens/sec", zh: "显示生成速度 tokens/sec", ja: "生成速度 tokens/sec 表示", ko: "tokens/sec 속도 표시" }],
  ["Chạy suy luận", { en: "Run Inference", fr: "Exécuter", de: "Ausführen", ru: "Запустить", zh: "运行推理", ja: "推論を実行", ko: "추론 실행" }],
  ["Sẵn sàng", { en: "Ready", fr: "Prêt", de: "Bereit", ru: "Готово", zh: "就绪", ja: "準備完了", ko: "준비됨" }],
  ["Chọn một model ở bảng bên trái (Hugging Face Base 2025–2026, Fine-Tuned / LoRA của bạn, Ollama hoặc Cloud API) rồi nhập câu hỏi bên dưới để chạy thử ngay!", { en: "Pick a model on the left (2025–2026 Hugging Face Base, your Fine-Tuned / LoRA, Ollama, or Cloud API), then enter a prompt below to run live inference!", fr: "Choisissez un modèle à gauche (Hugging Face 2025–2026, vos modèles Fine-Tunés / LoRA, Ollama ou API Cloud), puis saisissez votre requête ci-dessous !", de: "Wählen Sie links ein Modell (Hugging Face 2025–2026, eigenes Fine-Tuned / LoRA, Ollama oder Cloud-API) und geben Sie unten Ihren Prompt ein!", ru: "Выберите модель слева (Hugging Face 2025–2026, ваши Fine-Tuned / LoRA, Ollama или Cloud API) и введите запрос ниже!", zh: "在左侧选择一个模型（2025–2026 Hugging Face 基座、自微调 / LoRA、Ollama 或云端 API），然后在下方输入问题即可实时运行！", ja: "左側からモデル（2025–2026 Hugging Face ベース、自社 Fine-Tune / LoRA、Ollama、クラウド API）を選び、下の入力欄からすぐ実行できます！", ko: "왼쪽에서 모델(2025–2026 Hugging Face 베이스, 파인튜닝/LoRA, Ollama 또는 클라우드 API)을 선택한 뒤 아래에 프롬프트를 입력해 즉시 실행하세요!" }],
  ["Nhập câu hỏi hoặc yêu cầu kiểm thử model (Enter để chạy, Shift+Enter xuống dòng)...", { en: "Enter a prompt to test the active model (Enter to run, Shift+Enter for new line)...", fr: "Saisissez une question pour tester le modèle (Entrée pour lancer, Maj+Entrée nouvelle ligne)...", de: "Prompt zum Testen des Modells eingeben (Enter zum Starten, Shift+Enter Zeilenumbruch)...", ru: "Введите запрос для проверки модели (Enter — запуск, Shift+Enter — перенос)...", zh: "输入测试提示词（Enter 运行，Shift+Enter 换行）...", ja: "モデルを試すプロンプトを入力（Enter で実行、Shift+Enter で改行）...", ko: "모델을 테스트할 프롬프트를 입력하세요 (Enter 실행, Shift+Enter 줄바꿈)..." }],
  ["Chưa cài PyTorch / Transformers trên máy này", { en: "PyTorch / Transformers not installed on this host", fr: "PyTorch / Transformers non installés sur cette machine", de: "PyTorch / Transformers auf diesem Host nicht installiert", ru: "PyTorch / Transformers не установлены на этой машине", zh: "当前机器尚未安装 PyTorch / Transformers", ja: "このマシンに PyTorch / Transformers が未導入です", ko: "이 머신에 PyTorch / Transformers가 설치되어 있지 않습니다" }],
  ["Chưa cài", { en: "Not installed", fr: "Non installé", de: "Nicht installiert", ru: "Не установлено", zh: "未安装", ja: "未導入", ko: "미설치" }],
  ["Nhà cung cấp", { en: "Provider", fr: "Fournisseur", de: "Anbieter", ru: "Провайдер", zh: "服务商", ja: "プロバイダー", ko: "제공자" }],
  ["Quá trình suy luận", { en: "Reasoning trace", fr: "Raisonnement", de: "Gedankengang", ru: "Ход рассуждений", zh: "思考推理过程", ja: "思考プロセス", ko: "추론 과정" }],
];

// Sort longest Vietnamese phrase first to avoid partial substring collisions
const SORTED_PHRASES = [...PHRASES].sort((a, b) => b[0].length - a[0].length);

const SKIP_TAGS = new Set(["SCRIPT", "STYLE", "CODE", "PRE", "TEXTAREA", "INPUT", "NOSCRIPT"]);
const SKIP_ANCESTOR_SEL = "#lang-menu, #cmdk-list, .chat-box, .msg-user, .msg-bot, .md-body, pre, code, [data-i18n-skip], [data-no-i18n], [data-preact-root]";
const TRANSLATABLE_CONSOLE_HINTS = new Set([
  "Chọn một Job ở bảng trên để xem log trực tiếp...",
  "Sẵn sàng...",
  "Sẵn sàng cài đặt Enterprise Runtime...",
]);

let _currentLang = "vi";
let _applyingDom = false;

export function getLang() {
  return _currentLang;
}

export function getLangMeta(code = _currentLang) {
  return LANGUAGES.find((l) => l.code === code) || LANGUAGES[0];
}

export function loadSavedLang() {
  try {
    const saved = localStorage.getItem(LANG_STORAGE_KEY);
    if (saved && LANG_CODES.has(saved)) {
      _currentLang = saved;
      return _currentLang;
    }
  } catch (_) {}
  _currentLang = "vi";
  return _currentLang;
}

export function setLang(code) {
  const next = LANG_CODES.has(code) ? code : "vi";
  _currentLang = next;
  if (typeof document !== "undefined" && document.documentElement) {
    document.documentElement.lang = next;
  }
  try {
    if (typeof localStorage !== "undefined") localStorage.setItem(LANG_STORAGE_KEY, next);
  } catch (_) {}
  if (typeof window !== "undefined" && typeof window.dispatchEvent === "function") {
    window.dispatchEvent(new CustomEvent("evonet:lang-changed", { detail: { lang: next } }));
  }
  return next;
}

export function t(key, fallback = "") {
  const entry = DICT[key];
  if (!entry) return fallback || key;
  return entry[_currentLang] || entry.en || entry.vi || fallback || key;
}

function translateString(viText, lang) {
  if (!viText || lang === "vi") return viText;
  let out = viText;
  for (const [viPhrase, map] of SORTED_PHRASES) {
    if (out.includes(viPhrase)) {
      const repl = map[lang] || map.en;
      if (repl) out = out.split(viPhrase).join(repl);
    }
  }
  return out;
}

/**
 * Deeply translate ALL visible UI elements (explicit `data-i18n*` keys, nested text nodes via TreeWalker,
 * and dynamic `placeholder` / `title` attributes) while tracking `_evoOrigVi` + `_evoLastOut` so:
 *  - Dynamically updated KPIs / Doctor cards / Badges translate live on arrival
 *  - Switching between any of the 8 languages or back to Vietnamese (`vi`) is 100% lossless
 */
export function applyTranslations(root = document.body) {
  if (!root || _applyingDom) return;
  _applyingDom = true;
  try {
    const lang = _currentLang;

    // 1. Explicit keyed elements (data-i18n, data-i18n-placeholder, data-i18n-title)
    if (root.querySelectorAll) {
      root.querySelectorAll("[data-i18n]").forEach((el) => {
        const k = el.getAttribute("data-i18n");
        if (k && DICT[k]) el.textContent = t(k);
      });
      root.querySelectorAll("[data-i18n-placeholder]").forEach((el) => {
        const k = el.getAttribute("data-i18n-placeholder");
        if (k && DICT[k]) el.setAttribute("placeholder", t(k));
      });
      root.querySelectorAll("[data-i18n-title]").forEach((el) => {
        const k = el.getAttribute("data-i18n-title");
        if (k && DICT[k]) el.setAttribute("title", t(k));
      });
    }

    // 2. Full TreeWalker sweep over ALL visible text nodes (fixes nested <span>, <div>, .chip, .doc-detail, .msg-bot)
    if (typeof document !== "undefined" && typeof document.createTreeWalker === "function") {
      const walker = document.createTreeWalker(root, NodeFilter.SHOW_TEXT);
      let node;
      while ((node = walker.nextNode())) {
        const raw = node.nodeValue || "";
        if (!raw.trim()) continue;
        const parent = node.parentElement;
        if (!parent) continue;
        if (SKIP_TAGS.has(parent.tagName)) continue;
        if (parent.hasAttribute("data-i18n")) continue;
        if (parent.closest(SKIP_ANCESTOR_SEL)) continue;
        const inConsole = parent.closest(".console");
        if (inConsole) {
          const trimmedOrig = (node._evoOrigVi !== undefined ? node._evoOrigVi : raw).trim();
          if (!TRANSLATABLE_CONSOLE_HINTS.has(trimmedOrig)) continue;
        }

        // Detect when JS overwrote the node with fresh text vs our own previous translation
        if (node._evoOrigVi === undefined || raw !== node._evoLastOut) {
          node._evoOrigVi = raw;
        }
        const target = translateString(node._evoOrigVi, lang);
        node._evoLastOut = target;
        if (node.nodeValue !== target) {
          node.nodeValue = target;
        }
      }
    }

    // 3. Dynamic placeholder & title attributes on inputs, textareas & buttons
    if (root.querySelectorAll) {
      root.querySelectorAll("input[placeholder], textarea[placeholder]").forEach((el) => {
        if (el.hasAttribute("data-i18n-placeholder") || el.closest(SKIP_ANCESTOR_SEL)) return;
        const cur = el.getAttribute("placeholder") || "";
        if (el._evoOrigPlaceholder === undefined || cur !== el._evoLastPlaceholder) {
          el._evoOrigPlaceholder = cur;
        }
        const target = translateString(el._evoOrigPlaceholder, lang);
        el._evoLastPlaceholder = target;
        if (cur !== target) el.setAttribute("placeholder", target);
      });
    }
  } finally {
    _applyingDom = false;
  }
}

function _mutationNeedsTranslation(records) {
  if (!Array.isArray(records) || !records.length) return false;
  for (const rec of records) {
    const tgt = rec.target && rec.target.nodeType === 1 ? rec.target : rec.target && rec.target.parentElement;
    if (!tgt || !tgt.closest) continue;
    if (tgt.closest(SKIP_ANCESTOR_SEL)) continue;
    if (tgt.closest(".console")) continue;
    return true;
  }
  return false;
}

export function installDomAutoTranslator(container) {
  if (!container || typeof MutationObserver === "undefined") return null;
  let timer = null;
  const obs = new MutationObserver((records) => {
    if (_applyingDom || _currentLang === "vi") return;
    if (!_mutationNeedsTranslation(records)) return;
    if (timer) clearTimeout(timer);
    timer = setTimeout(() => applyTranslations(container), 120);
  });
  obs.observe(container, { childList: true, subtree: true, characterData: true });
  return obs;
}

if (typeof window !== "undefined") {
  window.evoI18n = {
    LANGUAGES,
    DICT,
    getLang,
    getLangMeta,
    setLang,
    t,
  };
}

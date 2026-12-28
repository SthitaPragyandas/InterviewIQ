import streamlit as st

LANDING_STYLES = """
<style>
:root {
  --page:#080b14;
  --panel:#101626;
  --panel-raised:#151d30;
  --accent:#8b5cf6;
  --accent-blue:#6366f1;
  --ink:#f8fafc;
  --muted:#a1a1aa;
  --border:#273248;
  --green:#22c55e;
}
html { scroll-behavior:smooth; }
.stApp {
  background:
    radial-gradient(ellipse at 78% 6%,rgba(99,102,241,.12),transparent 30%),
    radial-gradient(ellipse at 12% 26%,rgba(139,92,246,.10),transparent 28%),
    var(--page);
  color:var(--ink);
}
.block-container { max-width:1240px; padding:4.5rem 2rem 4rem; }
h1,h2,h3 { color:var(--ink)!important; letter-spacing:-.035em; }
h1 { font-size:clamp(2.6rem,6vw,4.8rem)!important; line-height:1.04!important; font-weight:750!important; }
h2 { font-size:clamp(1.9rem,3.5vw,3rem)!important; line-height:1.12!important; }
h3 { font-size:1.15rem!important; }
p, li { color:#d5d9e5; line-height:1.7; }
a { color:#c4b5fd!important; text-decoration:none!important; }
a:hover { color:#fff!important; }
.landing-nav {
  display:flex; align-items:center; justify-content:space-between; gap:1rem;
  border:1px solid rgba(148,163,184,.14); border-radius:16px; padding:.75rem 1rem;
  background:rgba(12,17,30,.88); backdrop-filter:blur(16px);
}
[data-testid="stMarkdownContainer"]:has(.landing-nav) { margin-bottom:0!important; }
.brand { color:var(--ink); font-size:1.13rem; font-weight:800; letter-spacing:-.03em; white-space:nowrap; }
.brand-mark { display:inline-grid; place-items:center; width:1.8rem; height:1.8rem; margin-right:.45rem;
  border-radius:9px; color:white; background:linear-gradient(135deg,var(--accent),var(--accent-blue)); }
.nav-links { display:flex; align-items:center; gap:clamp(.65rem,2vw,1.5rem); font-size:.9rem; }
.eyebrow { color:#c4b5fd!important; font-size:.76rem; font-weight:750; letter-spacing:.15em; text-transform:uppercase; }
.muted { color:var(--muted)!important; }
.hero-copy { max-width:38rem; }
.hero-subtitle { color:#cbd2e1; font-size:1.08rem; line-height:1.8; max-width:36rem; }
.trust-line { color:#b5c0d4; font-size:.9rem; }
.demo-window { overflow:hidden; border:1px solid rgba(167,139,250,.25); border-radius:20px; background:#0b1120;
  box-shadow:0 24px 65px rgba(0,0,0,.38); }
.demo-topbar { display:flex; align-items:center; justify-content:space-between; padding:.9rem 1rem; border-bottom:1px solid rgba(148,163,184,.13); }
.window-dots { color:#64748b; letter-spacing:.18em; }
.demo-tag { color:#c4b5fd; border:1px solid rgba(139,92,246,.3); padding:.25rem .55rem; border-radius:999px; font-size:.68rem; font-weight:700; letter-spacing:.09em; }
.demo-content { padding:1.2rem; }
.demo-meta { display:flex; justify-content:space-between; gap:.7rem; color:#98a3b8; font-size:.8rem; }
.demo-question { min-height:5rem; margin:1.2rem 0; color:#f1f5f9; font-size:1.12rem; font-weight:650; line-height:1.55; }
.demo-answer { border:1px solid #29334b; border-radius:12px; padding:.9rem; color:#7f8ba3; background:#0e1729; font-size:.86rem; }
.ai-status { color:#a7f3d0; font-size:.78rem; }
.section-space { height:2.5rem; }
.section-kicker { color:#c4b5fd; font-size:.75rem; font-weight:750; letter-spacing:.15em; text-transform:uppercase; }
.section-lead { max-width:46rem; color:var(--muted); font-size:1rem; line-height:1.8; }
.info-card { height:100%; min-height:12rem; padding:1.35rem; border:1px solid var(--border); border-radius:18px;
  background:linear-gradient(150deg,rgba(21,29,48,.94),rgba(16,22,38,.95)); }
.feature-card { height:auto; min-height:19rem; }
[data-testid="stHorizontalBlock"]:has(.feature-card) { margin-bottom:1rem; }
.card-icon { display:inline-grid; place-items:center; width:2.3rem; height:2.3rem; border-radius:12px; margin-bottom:.8rem;
  color:#d9ceff; background:rgba(139,92,246,.14); font-weight:800; }
.step-card { height:100%; padding:1.15rem; border-top:1px solid rgba(167,139,250,.45); background:rgba(16,22,38,.6); }
.step-number { color:#a78bfa; font-size:.78rem; font-weight:800; letter-spacing:.1em; }
.mode-card { height:100%; min-height:19rem; padding:1.5rem; border:1px solid var(--border); border-radius:20px; background:var(--panel); }
.mode-card.unavailable { background:linear-gradient(150deg,rgba(16,22,38,.92),rgba(13,17,28,.98)); }
.status-label { display:inline-block; padding:.3rem .6rem; border-radius:999px; font-size:.68rem; font-weight:750; letter-spacing:.08em; }
.status-ready { color:#bbf7d0; background:rgba(34,197,94,.12); }
.status-pending { color:#fde68a; background:rgba(234,179,8,.12); }
.flow-step { display:inline-block; margin:.25rem; padding:.65rem .8rem; border:1px solid var(--border); border-radius:12px; color:#e2e8f0; background:#111a2b; font-size:.84rem; }
.flow-arrow { color:#a78bfa; padding:0 .2rem; }
.report-preview { border:1px solid rgba(167,139,250,.26); border-radius:20px; padding:1.4rem; background:#0d1424; }
.score-number { color:#c4b5fd; font-size:2.6rem; font-weight:800; letter-spacing:-.05em; }
.quote-demo { padding:1rem; border-left:2px solid #8b5cf6; background:rgba(139,92,246,.06); border-radius:0 12px 12px 0; }
.site-footer { padding-top:1.5rem; border-top:1px solid var(--border); color:var(--muted); font-size:.85rem; }
.stButton > button { border-radius:12px; min-height:2.8rem; font-weight:700; border:1px solid rgba(167,139,250,.32); transition:transform .16s ease, box-shadow .16s ease; }
.stButton > button:hover { transform:translateY(-1px); box-shadow:0 10px 24px rgba(99,102,241,.2); border-color:#a78bfa; }
.stButton > button[kind="primary"] { color:white; border:0; background:linear-gradient(110deg,#8b5cf6,#6366f1); }
[data-testid="stHorizontalBlock"] { gap:1.15rem; }
@media (max-width:1180px) {
  [data-testid="stHorizontalBlock"]:has(.landing-nav) {
    display:grid!important; grid-template-columns:minmax(0,1fr) max-content;
    align-items:center; column-gap:.8rem; row-gap:.75rem;
  }
  [data-testid="stHorizontalBlock"]:has(.landing-nav) > [data-testid="stColumn"] {
    width:auto!important; min-width:0; max-width:none!important; flex:unset!important;
  }
  [data-testid="stHorizontalBlock"]:has(.landing-nav) > [data-testid="stColumn"]:nth-child(1) { grid-area:1 / 1; }
  [data-testid="stHorizontalBlock"]:has(.landing-nav) > [data-testid="stColumn"]:nth-child(2) { grid-area:2 / 1 / 3 / 3; }
  [data-testid="stHorizontalBlock"]:has(.landing-nav) > [data-testid="stColumn"]:nth-child(3) { grid-area:3 / 1 / 4 / 3; }
  [data-testid="stHorizontalBlock"]:has(.landing-nav) > [data-testid="stColumn"]:nth-child(4) { grid-area:1 / 2; }
}
@media (max-width:760px) {
  .block-container { padding:4rem 1rem 3rem; }
  .landing-nav { flex-wrap:wrap; }
  .nav-links { order:3; width:100%; justify-content:space-between; flex-wrap:wrap; }
  .info-card,.step-card,.mode-card { min-height:0; }
  .section-space { height:1.5rem; }
}
</style>
"""


def render_landing_page(is_signed_in=False):
    st.markdown(LANDING_STYLES, unsafe_allow_html=True)
    action = _render_navigation(is_signed_in)
    st.markdown('<div id="home"></div>', unsafe_allow_html=True)
    action = _render_hero(is_signed_in) or action
    _render_value_proposition()
    _render_how_it_works()
    action = _render_interview_modes(is_signed_in) or action
    _render_ai_flow()
    _render_report_preview()
    _render_features()
    _render_audience()
    action = _render_final_cta(is_signed_in) or action
    _render_footer()
    return action


def _render_navigation(is_signed_in):
    brand, links, account, demo = st.columns([1.35, 2.7, 2.3, 1.7], vertical_alignment="center")
    action = None
    with brand:
        st.markdown(
            '<a class="brand" href="#home"><span class="brand-mark">◈</span>InterviewIQ</a>',
            unsafe_allow_html=True,
        )
    with links:
        st.markdown(
            '<nav class="landing-nav nav-links">'
            '<a href="#home">Home</a><a href="#how-it-works">How it works</a>'
            '<a href="#features">Features</a><a href="#about">About</a></nav>',
            unsafe_allow_html=True,
        )
    with account:
        account_action, secondary_action = st.columns(2)
        if is_signed_in:
            if account_action.button("Dashboard", key="landing_dashboard", use_container_width=True):
                action = "dashboard"
            if secondary_action.button("Sign out", key="landing_sign_out", use_container_width=True):
                action = "signout"
        else:
            if account_action.button("Sign in", key="landing_sign_in", use_container_width=True):
                action = "login"
            if secondary_action.button("Create account", key="landing_sign_up", use_container_width=True):
                action = "signup"
    with demo:
        button_label = "Start interview" if is_signed_in else "Try free demo"
        if st.button(button_label, type="primary", key="landing_nav_demo", use_container_width=True):
            action = "start_interview" if is_signed_in else "demo"
    return action


def _render_hero(is_signed_in):
    with st.container(border=True):
        copy, preview = st.columns([1.05, 0.95], gap="large", vertical_alignment="center")
        with copy:
            st.markdown('<p class="eyebrow">Practice smarter. Interview better.</p>', unsafe_allow_html=True)
            st.title("Your Next Interview Starts Here.")
            st.markdown(
                '<p class="hero-subtitle">Prepare for your next opportunity with practice questions '
                'shaped by your resume and career goals. Get thoughtful feedback and find your next '
                'step toward a stronger answer.</p>',
                unsafe_allow_html=True,
            )
            start_requested = st.button(
                "Start interview" if is_signed_in else "Try the Free Demo",
                type="primary",
                key="landing_hero_start",
            )
            st.markdown(
                '<p class="trust-line">Practice at your own pace. Understand your strengths. '
                'Improve with every interview.</p>',
                unsafe_allow_html=True,
            )
        with preview:
            _render_hero_preview()
    st.markdown('<div class="section-space"></div>', unsafe_allow_html=True)
    if start_requested:
        return "start_interview" if is_signed_in else "demo"
    return None


# This shows a clearly labelled, static example of the text interview UI.
def _render_hero_preview():
    st.markdown(
        '<div class="demo-window">'
        '<div class="demo-topbar"><span class="window-dots">● ● ●</span>'
        '<span class="demo-tag">PRODUCT DEMO · NOT LIVE</span></div>'
        '<div class="demo-content"><p class="eyebrow">InterviewIQ AI Interview</p>'
        '<div class="demo-meta"><span>Python Developer</span><span>TEXT PRACTICE</span></div>'
        '<p class="demo-question">SAMPLE QUESTION<br>How would you explain the difference between '
        'multithreading and multiprocessing in Python?</p>'
        '<div class="demo-answer">Type a practice answer here…</div>'
        '<p class="ai-status">✦ Personalized practice preview</p></div></div>',
        unsafe_allow_html=True,
    )


def _render_value_proposition():
    _section_intro(
        "Prepare with purpose",
        "Everything You Need to Prepare for Your Next Interview",
        "InterviewIQ brings resume-informed questions, focused interview practice, and structured feedback together in one simple experience.",
    )
    cards = [
        ("✦", "Personalized preparation", "Practice questions are generated from your resume text and selected target role."),
        ("◉", "Realistic practice", "Work through a short mock interview in text mode at your own pace."),
        ("◎", "Structured evaluation", "Review an overall score, answer summaries, missing points, and resume fit."),
        ("↗", "A useful next step", "See relevant skills to explore and a practical project idea in your scorecard."),
    ]
    _render_card_grid(cards, columns=4)
    st.markdown('<div class="section-space"></div>', unsafe_allow_html=True)


def _render_how_it_works():
    _section_intro(
        "A simple four-step process",
        "Your Interview Preparation, Simplified",
        "Start with a text-based PDF resume and finish with feedback you can use in your next practice round.",
        anchor="how-it-works",
    )
    steps = [
        ("01", "Upload your resume", "Add a selectable-text PDF. It is parsed in memory for this session."),
        ("02", "Choose your target role", "Tell InterviewIQ which role you are preparing for."),
        ("03", "Practice with questions", "Receive three role- and resume-informed questions, then answer in text."),
        ("04", "Review your scorecard", "See question-level feedback, a score, resume fit, and suggestions."),
    ]
    columns = st.columns(4)
    for column, (number, title, body) in zip(columns, steps):
        with column:
            st.markdown(
                f'<div class="step-card"><span class="step-number">STEP {number}</span>'
                f'<h3>{title}</h3><p class="muted">{body}</p></div>',
                unsafe_allow_html=True,
            )
    st.markdown('<div class="section-space"></div>', unsafe_allow_html=True)


def _render_interview_modes(is_signed_in):
    _section_intro(
        "Choose how to practice",
        "Choose Text or Video Interview Practice",
        "Practice with personalized text questions or an interactive AI video interviewer.",
    )
    text_column, video_column = st.columns(2)
    with text_column:
        start_requested = _render_text_mode_card(is_signed_in)
    with video_column:
        video_requested = _render_video_mode_card()
    st.markdown('<div class="section-space"></div>', unsafe_allow_html=True)
    if video_requested:
        return "start_video_interview"
    if start_requested:
        return "start_interview" if is_signed_in else "demo"
    return None


# This shows the available text practice mode and its working CTA.
def _render_text_mode_card(is_signed_in):
    st.markdown(
        '<div class="mode-card"><span class="status-label status-ready">TEXT MODE SUPPORTED</span>'
        '<h3 style="margin-top:1rem">▤ &nbsp; Text Interview</h3>'
        '<p class="muted">Practice with three personalized questions and a structured scorecard. '
        'AI generation requires GROQ_API_KEY in the app environment.</p>'
        '<ul><li>Resume-informed questions</li><li>Type and submit your answers</li>'
        '<li>Review question-level feedback</li><li>No video setup needed</li></ul></div>',
        unsafe_allow_html=True,
    )
    return st.button(
        "Start interview" if is_signed_in else "Try text demo",
        type="primary",
        key="landing_text_start",
        use_container_width=True,
    )


# This displays the working video interview option and its existing onboarding entry point.
def _render_video_mode_card():
    st.markdown(
        '<div class="mode-card"><span class="status-label status-ready">'
        'AVAILABLE</span><h3 style="margin-top:1rem">▣ &nbsp; Video Interview</h3>'
        '<p class="muted">Practice three personalized questions with a face-to-face AI interviewer, '
        'then review feedback in a structured scorecard.</p>'
        '<ul><li>Resume-informed interview questions</li>'
        '<li>Speak your answers aloud</li>'
        '<li>Interactive AI avatar</li>'
        '<li>Structured interview feedback</li></ul>'
        '</div>',
        unsafe_allow_html=True,
    )
    return st.button(
        "Start Video Interview",
        type="primary",
        key="landing_video_start",
        use_container_width=True,
    )


def _render_ai_flow():
    _section_intro(
        "Context, not randomness",
        "More Than Just Random Interview Questions",
        "When configured, the flow sends the selected role and extracted resume text to Groq for question generation and answer evaluation. Provider keys stay in the app environment.",
    )
    st.markdown(
        '<div style="text-align:center;padding:1rem 0 0">'
        '<span class="flow-step">PDF Resume</span><span class="flow-arrow">→</span>'
        '<span class="flow-step">Role Context</span><span class="flow-arrow">→</span>'
        '<span class="flow-step">Practice Questions</span><span class="flow-arrow">→</span>'
        '<span class="flow-step">Your Answers</span><span class="flow-arrow">→</span>'
        '<span class="flow-step">Scorecard</span></div>',
        unsafe_allow_html=True,
    )
    capability_cards = [
        ("◈", "Resume understanding", "Extract selectable text from a PDF resume for this interview session."),
        ("✦", "Context-aware questions", "Generate three questions using the chosen role and resume text."),
        ("◎", "Answer evaluation", "Receive a consistent question-level score and short feedback."),
        ("↗", "Actionable suggestions", "Review missing points and a project idea to guide further practice."),
    ]
    _render_card_grid(capability_cards, columns=4)
    st.markdown('<div class="section-space"></div>', unsafe_allow_html=True)


def _render_report_preview():
    _section_intro(
        "Feedback you can use",
        "Understand Your Interview Performance",
        "The scorecard summarizes your answers and suggests what to improve. The preview shows its fields without inventing candidate scores.",
    )
    report, feedback = st.columns([0.85, 1.15], gap="large")
    with report:
        st.markdown(
            '<div class="report-preview"><span class="demo-tag">SCORECARD PREVIEW · NO SAMPLE SCORES</span>'
            '<p class="muted" style="margin-top:1rem">INTERVIEW SCORE</p>'
            '<div class="score-number">Your result</div>'
            '<div style="display:flex;justify-content:space-between;margin-top:1.2rem">'
            '<span class="muted">Resume fit</span><b>Role-specific</b></div>'
            '<div style="display:flex;justify-content:space-between;margin-top:.7rem">'
            '<span class="muted">Answer feedback</span><b>Per question</b></div></div>',
            unsafe_allow_html=True,
        )
    with feedback:
        st.markdown('<div class="quote-demo"><b>Strengths and gaps</b><p class="muted">Specific strengths and missing points are summarized for each answer.</p></div>', unsafe_allow_html=True)
        st.markdown('<div style="height:.8rem"></div>', unsafe_allow_html=True)
        st.markdown('<div class="quote-demo"><b>Next step</b><p class="muted">Review skills to explore and a practical project idea based on your role and resume.</p></div>', unsafe_allow_html=True)
        st.caption("This preview shows scorecard fields, not fabricated candidate results.")
    st.markdown('<div class="section-space"></div>', unsafe_allow_html=True)


def _render_features():
    _section_intro(
        "A focused first experience",
        "Built for Smarter Interview Preparation",
        "Feature descriptions below reflect the current demo and account flows. Provider limits are noted where applicable.",
        anchor="features",
    )
    features = [
        ("01", "Resume-based preparation", "Question generation uses extracted resume text and your target role."),
        ("02", "Text interview mode", "Practice with three questions and submit written answers."),
        ("03", "AI question generation", "Groq generates role- and resume-informed questions when configured."),
        ("04", "Structured evaluation", "The scorecard gives answer summaries, scores, and missing points."),
        ("05", "Performance scorecard", "Review your overall practice score, resume fit, and project suggestion."),
        ("06", "Temporary demo", "Demo answers and scorecards are not saved after the session."),
        ("07", "Video interview", "Available through the existing Beyond Presence AI interviewer."),
        ("08", "Saved interview history", "Signed-in users can revisit completed scorecards and answers saved in Qdrant."),
    ]
    _render_card_grid(features, columns=4, card_class="feature-card")
    st.markdown('<div class="section-space"></div>', unsafe_allow_html=True)


def _render_audience():
    _section_intro(
        "For your next step",
        "Prepare for the Opportunities Ahead",
        "A low-pressure place to practice how you explain your experience.",
        anchor="about",
    )
    _render_card_grid(
        [
            ("◎", "Students and graduates", "Build confidence before your first professional interview."),
            ("↗", "Job seekers", "Practice explaining relevant projects and technical choices."),
            ("✦", "Working professionals", "Prepare clear examples for a role change or new opportunity."),
        ],
        columns=3,
    )
    st.markdown('<div class="section-space"></div>', unsafe_allow_html=True)


def _render_final_cta(is_signed_in):
    with st.container(border=True):
        st.markdown(
            '<p class="eyebrow">Your next opportunity deserves better preparation</p>'
            '<h2>Turn every practice round into an opportunity to improve.</h2>'
            '<p class="section-lead">Start with your target role and a text-based PDF resume.</p>',
            unsafe_allow_html=True,
        )
        start_requested = st.button(
            "Start interview" if is_signed_in else "Try the Free Demo",
            type="primary",
            key="landing_final_start",
        )
    st.markdown('<div class="section-space"></div>', unsafe_allow_html=True)
    if start_requested:
        return "start_interview" if is_signed_in else "demo"
    return None


def _render_footer():
    st.markdown(
        '<footer class="site-footer"><p><span class="brand-mark">◈</span> '
        '<b style="color:#f8fafc">InterviewIQ</b> · Resume-informed interview practice.</p>'
        '<p>Demo sessions are temporary. Signed-in interviews save answers and scorecards to Qdrant; uploaded '
        'PDFs and extracted resume text are not saved. When configured, resume text is sent to Groq for AI features. '
        'Privacy and terms pages are not published in this build.</p>'
        '<p>© InterviewIQ · Practice feedback is for learning, not hiring decisions.</p></footer>',
        unsafe_allow_html=True,
    )


def _section_intro(kicker, title, description, anchor=None):
    if anchor:
        st.markdown(f'<div id="{anchor}"></div>', unsafe_allow_html=True)
    st.markdown(f'<p class="section-kicker">{kicker}</p>', unsafe_allow_html=True)
    st.header(title)
    st.markdown(f'<p class="section-lead">{description}</p>', unsafe_allow_html=True)


def _render_card_grid(cards, columns, card_class="info-card"):
    for offset in range(0, len(cards), columns):
        row = st.columns(columns)
        for column, card in zip(row, cards[offset:offset + columns]):
            marker, title, body = card
            with column:
                st.markdown(
                    f'<div class="info-card {card_class}"><span class="card-icon">{marker}</span>'
                    f'<h3>{title}</h3><p class="muted">{body}</p></div>',
                    unsafe_allow_html=True,
                )

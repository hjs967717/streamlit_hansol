import streamlit as st
import json
from openai import OpenAI
from urllib.parse import quote

st.set_page_config(page_title="🎵 음악 추천 서비스", page_icon="🎵", layout="wide")

# ── 유틸 ──────────────────────────────────────────────────
def youtube_search_url(title: str, artist: str) -> str:
    query = quote(f"{title} {artist} official")
    return f"https://www.youtube.com/results?search_query={query}"

def youtube_artist_url(artist: str) -> str:
    query = quote(f"{artist} official")
    return f"https://www.youtube.com/results?search_query={query}"

def get_recommendations(client: OpenAI, prompt: str, num: int) -> list[dict]:
    system = (
        "당신은 음악 큐레이터입니다. 반드시 아래 JSON 스키마로만 응답하세요. "
        "다른 텍스트는 절대 포함하지 마세요.\n"
        '{"songs": [{"title": "곡 제목", "artist": "아티스트명", "reason": "추천 이유(2문장)"}]}'
    )
    response = client.chat.completions.create(
        model="gpt-4o-mini",
        messages=[
            {"role": "system", "content": system},
            {"role": "user", "content": prompt},
        ],
        temperature=0.8,
        response_format={"type": "json_object"},
    )
    data = json.loads(response.choices[0].message.content)
    return data.get("songs", [])[:num]

def get_artist_songs(client: OpenAI, artist: str, exclude: list[str], num: int = 5) -> list[dict]:
    exclude_str = ", ".join(exclude) if exclude else "없음"
    prompt = (
        f"아티스트 '{artist}'의 대표곡 또는 추천할 만한 노래 {num}곡을 추천해주세요. "
        f"이미 추천한 곡({exclude_str})은 제외하고 다양하게 골라주세요."
    )
    return get_recommendations(client, prompt, num)

def render_song_card(song: dict, idx: int, client: OpenAI, card_key_prefix: str):
    title = song.get("title", "")
    artist = song.get("artist", "")
    reason = song.get("reason", "")
    yt_url = youtube_search_url(title, artist)

    with st.container(border=True):
        col_num, col_info, col_btn = st.columns([0.5, 6, 2.5])

        with col_num:
            st.markdown(f"### {idx}")

        with col_info:
            st.markdown(
                f"**[🎵 {title}]({yt_url})**  \n"
                f"<span style='color:#888;font-size:0.85em;'>🎤 {artist}</span>",
                unsafe_allow_html=True,
            )
            with st.expander("추천 이유 보기"):
                st.caption(reason)

        with col_btn:
            st.markdown("<div style='height:6px'></div>", unsafe_allow_html=True)
            # 유튜브 바로가기
            st.link_button("▶ YouTube", yt_url, use_container_width=True)
            # 아티스트 더보기
            artist_key = f"{card_key_prefix}_artist_{idx}"
            if st.button(f"🎤 {artist} 더보기", key=artist_key, use_container_width=True):
                st.session_state[f"show_artist_{card_key_prefix}"] = artist
                st.session_state[f"artist_songs_{card_key_prefix}"] = None

    # 아티스트 추가 추천 패널
    if st.session_state.get(f"show_artist_{card_key_prefix}") == artist:
        _render_artist_panel(client, artist, [title], card_key_prefix)


def _render_artist_panel(client: OpenAI, artist: str, exclude: list[str], prefix: str):
    panel_key = f"artist_songs_{prefix}"
    if st.session_state.get(panel_key) is None:
        with st.spinner(f"🎤 {artist}의 다른 추천곡을 불러오는 중..."):
            try:
                songs = get_artist_songs(client, artist, exclude)
                st.session_state[panel_key] = songs
            except Exception as e:
                st.error(f"불러오기 실패: {e}")
                st.session_state[panel_key] = []

    songs = st.session_state.get(panel_key, [])
    if not songs:
        return

    yt_artist = youtube_artist_url(artist)
    with st.container(border=True):
        st.markdown(
            f"#### 🎤 [{artist}]({yt_artist}) 의 추천곡",
            unsafe_allow_html=True,
        )
        cols = st.columns(len(songs))
        for i, s in enumerate(songs):
            with cols[i]:
                yt = youtube_search_url(s["title"], s["artist"])
                st.link_button(
                    f"🎵 {s['title']}",
                    yt,
                    use_container_width=True,
                )
                st.caption(s.get("reason", "")[:60] + "…" if s.get("reason") else "")

        if st.button("✖ 닫기", key=f"close_{prefix}_{artist}"):
            st.session_state[f"show_artist_{prefix}"] = None
            st.session_state[panel_key] = None


# ── 세션 초기화 ────────────────────────────────────────────
for key in ["recommendations", "show_artist_main", "artist_songs_main"]:
    if key not in st.session_state:
        st.session_state[key] = None

# ── 사이드바 ───────────────────────────────────────────────
with st.sidebar:
    st.header("⚙️ 설정")
    api_key = st.text_input("OpenAI API Key", type="password", placeholder="sk-...")
    st.caption("API 키는 서버에 저장되지 않습니다.")
    st.divider()
    st.markdown("**사용 방법**")
    st.markdown("1. API 키 입력\n2. 설문 작성\n3. **노래 추천받기** 클릭\n4. 곡 클릭 → YouTube 이동\n5. 아티스트 버튼 → 더보기")

# ── 메인 ──────────────────────────────────────────────────
st.title("🎵 나만의 음악 추천 서비스")
st.markdown("설문을 완성하고 지금 기분에 딱 맞는 플레이리스트를 받아보세요!")
st.divider()

st.subheader("📋 설문 조사")

col1, col2 = st.columns(2)

with col1:
    mood = st.selectbox(
        "1. 지금 기분이 어때요?",
        ["설레고 행복해요", "차분하고 여유로워요", "신나고 에너지 넘쳐요",
         "조금 우울하거나 감성적이에요", "집중이 필요해요", "피곤하고 지쳐요"],
    )
    activity = st.selectbox(
        "2. 지금 무엇을 하고 있나요?",
        ["공부 / 작업 중", "운동 중", "드라이브 중", "집에서 쉬는 중",
         "잠들기 전", "친구와 함께", "혼자 있고 싶어요"],
    )

with col2:
    genre = st.multiselect(
        "3. 선호 장르 (복수 선택 가능)",
        ["K-POP", "팝(Pop)", "R&B / 소울", "힙합", "인디 / 어쿠스틱",
         "클래식 / 재즈", "록 / 메탈", "일렉트로닉 / EDM", "발라드"],
        default=["K-POP"],
    )
    era = st.selectbox(
        "4. 좋아하는 음악 시대는?",
        ["최신곡 (2020년대)", "2010년대", "2000년대", "90년대", "시대 상관없어요"],
    )

language = st.radio(
    "5. 가사 언어 선호도",
    ["한국어", "영어", "상관없어요"],
    horizontal=True,
)
num_songs = st.slider("6. 추천받고 싶은 곡 수", min_value=3, max_value=10, value=5)
extra = st.text_area(
    "7. 추가 요청 (선택)",
    placeholder="예: 아이유 스타일, 비 오는 날 듣기 좋은 노래...",
    max_chars=200,
)

st.divider()

if st.button("🎶 노래 추천받기", type="primary", use_container_width=True):
    if not api_key:
        st.error("사이드바에서 OpenAI API Key를 먼저 입력해주세요.")
    elif not genre:
        st.warning("선호 장르를 하나 이상 선택해주세요.")
    else:
        prompt = (
            f"현재 기분: {mood}, 활동: {activity}, 선호 장르: {', '.join(genre)}, "
            f"선호 시대: {era}, 가사 언어: {language}, 추가 요청: {extra or '없음'}. "
            f"이 조건에 맞는 노래 {num_songs}곡을 추천해주세요."
        )
        with st.spinner("✨ AI가 플레이리스트를 만들고 있어요..."):
            try:
                client = OpenAI(api_key=api_key)
                songs = get_recommendations(client, prompt, num_songs)
                st.session_state["recommendations"] = songs
                st.session_state["client"] = client
                st.session_state["show_artist_main"] = None
                st.session_state["artist_songs_main"] = None
            except Exception as e:
                err = str(e)
                if "401" in err or "authentication" in err.lower():
                    st.error("API 키가 올바르지 않습니다.")
                else:
                    st.error(f"오류: {err}")

# ── 추천 결과 렌더링 ───────────────────────────────────────
if st.session_state.get("recommendations"):
    songs = st.session_state["recommendations"]
    client = st.session_state.get("client")

    st.divider()
    st.subheader(f"🎉 추천 플레이리스트 ({len(songs)}곡)")
    st.caption("곡 제목 클릭 또는 ▶ YouTube 버튼으로 유튜브에서 바로 들어보세요!")

    for i, song in enumerate(songs, 1):
        render_song_card(song, i, client, "main")

    st.divider()
    st.caption("💡 링크를 클릭하면 YouTube 검색 결과로 이동합니다.")

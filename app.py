import os
import streamlit as st
import pandas as pd
import libsql_experimental as libsql

# 페이지 설정
st.set_page_config(page_title="의류 재고 및 상품 관리 시스템", page_icon="🧥", layout="wide")

# DB 연결 함수 (Streamlit Secrets 또는 로컬 SQLite 폴백 지원)
@st.cache_resource
def get_connection():
    url = st.secrets.get("TURSO_DATABASE_URL", os.getenv("TURSO_DATABASE_URL", ""))
    auth_token = st.secrets.get("TURSO_AUTH_TOKEN", os.getenv("TURSO_AUTH_TOKEN", ""))
    if url and auth_token:
        conn = libsql.connect("clothes.db", sync_url=url, auth_token=auth_token)
        conn.sync()
    else:
        # 로컬 테스트용 SQLite
        conn = libsql.connect("clothes_local.db")
    return conn

def init_db():
    conn = get_connection()
    cur = conn.cursor()
    cur.execute("PRAGMA foreign_keys = ON;")
    cur.execute("""
        CREATE TABLE IF NOT EXISTS categories (
            category_id INTEGER PRIMARY KEY AUTOINCREMENT,
            category_name TEXT NOT NULL UNIQUE,
            description TEXT
        );
    """)
    cur.execute("""
        CREATE TABLE IF NOT EXISTS suppliers (
            supplier_id INTEGER PRIMARY KEY AUTOINCREMENT,
            supplier_name TEXT NOT NULL,
            contact_phone TEXT,
            location TEXT
        );
    """)
    cur.execute("""
        CREATE TABLE IF NOT EXISTS clothes (
            cloth_id INTEGER PRIMARY KEY AUTOINCREMENT,
            cloth_name TEXT NOT NULL,
            category_id INTEGER NOT NULL,
            supplier_id INTEGER NOT NULL,
            size TEXT NOT NULL,
            color TEXT NOT NULL,
            price INTEGER NOT NULL CHECK(price >= 0),
            stock_qty INTEGER NOT NULL CHECK(stock_qty >= 0),
            season TEXT,
            FOREIGN KEY (category_id) REFERENCES categories(category_id) ON DELETE RESTRICT,
            FOREIGN KEY (supplier_id) REFERENCES suppliers(supplier_id) ON DELETE RESTRICT
        );
    """)

    # 초기 샘플 데이터 삽입 (비어있을 경우에만)
    cur.execute("SELECT COUNT(*) FROM categories;")
    if cur.fetchone()[0] == 0:
        categories_data = [
            (1, '아우터', '코트, 자켓, 패딩 등 외투류'),
            (2, '상의', '티셔츠, 셔츠, 니트, 맨투맨'),
            (3, '하의', '데님 팬츠, 슬랙스, 스커트'),
            (4, '원피스', '캐주얼 및 포멀 원피스'),
            (5, '액세서리', '모자, 가방, 머플러 등 잡화')
        ]
        cur.executemany("INSERT INTO categories VALUES (?, ?, ?);", categories_data)

    cur.execute("SELECT COUNT(*) FROM suppliers;")
    if cur.fetchone()[0] == 0:
        suppliers_data = [
            (1, '무드어패럴', '02-1234-5678', '서울 성동구'),
            (2, '어반클로젯', '02-2345-6789', '서울 동대문구'),
            (3, '코지니트웨어', '031-987-6543', '경기 성남시'),
            (4, '데님스튜디오', '02-3456-7890', '서울 마포구')
        ]
        cur.executemany("INSERT INTO suppliers VALUES (?, ?, ?, ?);", suppliers_data)

    cur.execute("SELECT COUNT(*) FROM clothes;")
    if cur.fetchone()[0] == 0:
        clothes_data = [
            (1, '오버핏 울 트렌치 코트', 1, 1, 'L', '베이지', 129000, 15, '봄/가을'),
            (2, '헤비 덕다운 숏패딩', 1, 2, 'XL', '블랙', 159000, 8, '겨울'),
            (3, '코튼 옥스포드 버튼다운 셔츠', 2, 1, 'M', '화이트', 45000, 25, '사계절'),
            (4, '캐시미어 블렌드 라운드 니트', 2, 3, 'M', '차콜', 69000, 0, '겨울'),
            (5, '와이드 스트레이트 셀비지 데님', 3, 4, 'L', '인디고', 58000, 19, '사계절'),
            (6, '투턱 와이드 모직 슬랙스', 3, 1, 'M', '블랙', 52000, 12, '봄/가을'),
            (7, '플리츠 미디 셔츠 원피스', 4, 2, 'S', '네이비', 79000, 6, '봄/가을'),
            (8, '린넨 썸머 반팔 자켓', 1, 2, 'M', '아이보리', 84000, 0, '여름'),
            (9, '헤비웨이트 피그먼트 맨투맨', 2, 4, 'XL', '다크그린', 42000, 30, '봄/가을'),
            (10, '울 체크 머플러', 5, 3, 'FREE', '버건디', 29000, 14, '겨울'),
            (11, '코듀로이 볼캡', 5, 4, 'FREE', '브라운', 25000, 22, '사계절'),
            (12, '플라워 쉬폰 롱 원피스', 4, 2, 'S', '핑크', 68000, 4, '여름')
        ]
        cur.executemany("INSERT INTO clothes VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?);", clothes_data)

    conn.commit()
    if "TURSO_DATABASE_URL" in st.secrets:
        conn.sync()

init_db()
conn = get_connection()

def run_query(query, params=(), fetch=False):
    cur = conn.cursor()
    cur.execute(query, params)
    if fetch:
        cols = [desc[0] for desc in cur.description]
        rows = cur.fetchall()
        return pd.DataFrame(rows, columns=cols)
    else:
        conn.commit()
        if "TURSO_DATABASE_URL" in st.secrets:
            conn.sync()

# 사이드바 메뉴
st.sidebar.title("🧥 의류 관리 시스템")
menu = st.sidebar.radio(
    "항목 메뉴",
    ["🔍 의류 조회", "➕ 의류 등록", "✏️ 의류 수정", "🗑️ 의류 삭제", "🏷️ 카테고리/공급처 관리"]
)

st.title("🧥 의류 재고 및 상품 관리 시스템")
st.caption("Turso Cloud DB + Streamlit 기반 데이터베이스 응용시스템")

# ---------------------------------------------------------
# 1. 의류 조회 (검색 + 상세정보 + 통계)
# ---------------------------------------------------------
if menu == "🔍 의류 조회":
    st.subheader("🔍 검색 조건")
    col1, col2, col3 = st.columns([3, 1.5, 1.5])
    with col1:
        keyword = st.text_input("검색 키워드", placeholder="상품명, 색상, 공급업체명 입력...")
    with col2:
        cat_df = run_query("SELECT category_id, category_name FROM categories", fetch=True)
        cat_options = ["전체"] + cat_df["category_name"].tolist()
        selected_cat = st.selectbox("카테고리 필터", cat_options)
    with col3:
        season_filter = st.selectbox("시즌 필터", ["전체", "봄/가을", "여름", "겨울", "사계절"])

    sql = """
        SELECT 
            c.cloth_id AS 상품ID,
            c.cloth_name AS 상품명,
            cat.category_name AS 카테고리,
            s.supplier_name AS 공급업체,
            c.size AS 사이즈,
            c.color AS 색상,
            c.price AS 가격,
            c.stock_qty AS 재고수량,
            CASE WHEN c.stock_qty > 0 THEN '판매중' ELSE '품절' END AS 판매상태,
            c.season AS 시즌
        FROM clothes c
        JOIN categories cat ON c.category_id = cat.category_id
        JOIN suppliers s ON c.supplier_id = s.supplier_id
        WHERE 1=1
    """
    params = []
    if keyword:
        sql += " AND (c.cloth_name LIKE ? OR c.color LIKE ? OR s.supplier_name LIKE ?)"
        kw = f"%{keyword}%"
        params.extend([kw, kw, kw])
    if selected_cat != "전체":
        sql += " AND cat.category_name = ?"
        params.append(selected_cat)
    if season_filter != "전체":
        sql += " AND c.season = ?"
        params.append(season_filter)

    sql += " ORDER BY c.cloth_id ASC"
    df = run_query(sql, tuple(params), fetch=True)

    left_col, right_col = st.columns([2.3, 1])
    with left_col:
        st.markdown(f"### 📋 검색 결과 (총 {len(df)}건)")
        st.dataframe(df, use_container_width=True, hide_index=True)

        # 하단 통계 카드
        st.markdown("### 📊 의류 재고 통계")
        all_df = run_query("SELECT stock_qty, price FROM clothes", fetch=True)
        t1, t2, t3 = st.columns(3)
        t1.metric("총 등록 상품 수", f"{len(all_df)} 종")
        t2.metric("판매 가능 상품", f"{len(all_df[all_df['stock_qty'] > 0])} 종")
        t3.metric("품절 상품", f"{len(all_df[all_df['stock_qty'] == 0])} 종")

    with right_col:
        st.markdown("### 📄 선택한 상품 상세 정보")
        if not df.empty:
            selected_id = st.selectbox(
                "상세 조회할 상품 선택",
                df["상품ID"].tolist(),
                format_func=lambda x: f"[{x}] {df[df['상품ID']==x]['상품명'].values[0]}"
            )
            detail = df[df["상품ID"] == selected_id].iloc[0]
            with st.container(border=True):
                st.write(f"**상품ID:** {detail['상품ID']}")
                st.write(f"**상품명:** {detail['상품명']}")
                st.write(f"**카테고리:** {detail['카테고리']}")
                st.write(f"**공급업체:** {detail['공급업체']}")
                st.write(f"**사이즈 / 색상:** {detail['사이즈']} / {detail['색상']}")
                st.write(f"**판매가격:** {detail['가격']:,}원")
                st.write(f"**재고수량:** {detail['재고수량']}개 ({detail['판매상태']})")
                st.write(f"**시즌:** {detail['시즌']}")

            # 동일 카테고리 관련 상품
            st.markdown("### 🔗 동일 카테고리 관련 상품")
            related_df = df[(df["카테고리"] == detail["카테고리"]) & (df["상품ID"] != selected_id)][["상품ID", "상품명", "가격", "판매상태"]]
            st.dataframe(related_df, use_container_width=True, hide_index=True)
        else:
            st.info("검색 결과가 없습니다.")

# ---------------------------------------------------------
# 2. 의류 등록 (INSERT + 유효성 검증)
# ---------------------------------------------------------
elif menu == "➕ 의류 등록":
    st.subheader("➕ 신규 의류 상품 등록")
    cat_df = run_query("SELECT category_id, category_name FROM categories", fetch=True)
    sup_df = run_query("SELECT supplier_id, supplier_name FROM suppliers", fetch=True)

    with st.form("add_cloth_form"):
        cloth_name = st.text_input("상품명 *", placeholder="예: 오버핏 캐시미어 코트")
        c1, c2 = st.columns(2)
        with c1:
            cat_name = st.selectbox("카테고리 *", cat_df["category_name"].tolist())
            size = st.selectbox("사이즈 *", ["S", "M", "L", "XL", "FREE"])
            price = st.number_input("판매가격 (원) *", min_value=0, step=1000, value=39000)
        with c2:
            sup_name = st.selectbox("공급업체 *", sup_df["supplier_name"].tolist())
            color = st.text_input("색상 *", placeholder="예: 블랙, 네이비, 베이지")
            stock_qty = st.number_input("초기 재고수량 *", min_value=0, step=1, value=10)
        season = st.selectbox("시즌", ["봄/가을", "여름", "겨울", "사계절"])

        submitted = st.form_submit_button("등록하기", type="primary", use_container_width=True)
        if submitted:
            if not cloth_name.strip() or not color.strip():
                st.error("⚠️ 상품명과 색상은 필수 입력 항목입니다.")
            else:
                cat_id = int(cat_df[cat_df["category_name"] == cat_name]["category_id"].values[0])
                sup_id = int(sup_df[sup_df["supplier_name"] == sup_name]["supplier_id"].values[0])
                run_query(
                    """INSERT INTO clothes (cloth_name, category_id, supplier_id, size, color, price, stock_qty, season)
                       VALUES (?, ?, ?, ?, ?, ?, ?, ?)""",
                    (cloth_name.strip(), cat_id, sup_id, size, color.strip(), int(price), int(stock_qty), season)
                )
                st.success(f"✅ '{cloth_name}' 상품이 성공적으로 등록되었습니다!")

# ---------------------------------------------------------
# 3. 의류 수정 (UPDATE)
# ---------------------------------------------------------
elif menu == "✏️ 의류 수정":
    st.subheader("✏️ 기존 의류 정보 수정")
    clothes_df = run_query("SELECT * FROM clothes ORDER BY cloth_id ASC", fetch=True)
    cat_df = run_query("SELECT category_id, category_name FROM categories", fetch=True)
    sup_df = run_query("SELECT supplier_id, supplier_name FROM suppliers", fetch=True)

    if clothes_df.empty:
        st.warning("수정할 상품이 없습니다.")
    else:
        target_id = st.selectbox(
            "수정할 상품 선택",
            clothes_df["cloth_id"].tolist(),
            format_func=lambda x: f"[{x}] {clothes_df[clothes_df['cloth_id']==x]['cloth_name'].values[0]}"
        )
        row = clothes_df[clothes_df["cloth_id"] == target_id].iloc[0]

        cur_cat_name = cat_df[cat_df["category_id"] == row["category_id"]]["category_name"].values[0]
        cur_sup_name = sup_df[sup_df["supplier_id"] == row["supplier_id"]]["supplier_name"].values[0]
        sizes = ["S", "M", "L", "XL", "FREE"]
        seasons = ["봄/가을", "여름", "겨울", "사계절"]

        with st.form("edit_cloth_form"):
            new_name = st.text_input("상품명 *", value=row["cloth_name"])
            c1, c2 = st.columns(2)
            with c1:
                new_cat = st.selectbox("카테고리 *", cat_df["category_name"].tolist(), index=cat_df["category_name"].tolist().index(cur_cat_name))
                new_size = st.selectbox("사이즈 *", sizes, index=sizes.index(row["size"]) if row["size"] in sizes else 0)
                new_price = st.number_input("판매가격 (원) *", min_value=0, step=1000, value=int(row["price"]))
            with c2:
                new_sup = st.selectbox("공급업체 *", sup_df["supplier_name"].tolist(), index=sup_df["supplier_name"].tolist().index(cur_sup_name))
                new_color = st.text_input("색상 *", value=row["color"])
                new_stock = st.number_input("재고수량 *", min_value=0, step=1, value=int(row["stock_qty"]))
            new_season = st.selectbox("시즌", seasons, index=seasons.index(row["season"]) if row["season"] in seasons else 0)

            updated = st.form_submit_button("수정하기", type="primary", use_container_width=True)
            if updated:
                if not new_name.strip() or not new_color.strip():
                    st.error("⚠️ 상품명과 색상은 비워둘 수 없습니다.")
                else:
                    new_cat_id = int(cat_df[cat_df["category_name"] == new_cat]["category_id"].values[0])
                    new_sup_id = int(sup_df[sup_df["supplier_name"] == new_sup]["supplier_id"].values[0])
                    run_query(
                        """UPDATE clothes
                           SET cloth_name=?, category_id=?, supplier_id=?, size=?, color=?, price=?, stock_qty=?, season=?
                           WHERE cloth_id=?""",
                        (new_name.strip(), new_cat_id, new_sup_id, new_size, new_color.strip(), int(new_price), int(new_stock), new_season, int(target_id))
                    )
                    st.success(f"✅ 상품 ID [{target_id}] 정보가 수정되었습니다!")

# ---------------------------------------------------------
# 4. 의류 삭제 (DELETE + 확인 절차)
# ---------------------------------------------------------
elif menu == "🗑️ 의류 삭제":
    st.subheader("🗑️ 의류 상품 삭제")
    clothes_df = run_query("""
        SELECT c.cloth_id, c.cloth_name, cat.category_name, c.size, c.color, c.price, c.stock_qty
        FROM clothes c
        JOIN categories cat ON c.category_id = cat.category_id
        ORDER BY c.cloth_id ASC
    """, fetch=True)

    if clothes_df.empty:
        st.warning("삭제할 상품이 없습니다.")
    else:
        del_id = st.selectbox(
            "삭제할 상품 선택",
            clothes_df["cloth_id"].tolist(),
            format_func=lambda x: f"[{x}] {clothes_df[clothes_df['cloth_id']==x]['cloth_name'].values[0]}"
        )
        del_row = clothes_df[clothes_df["cloth_id"] == del_id].iloc[0]

        st.warning(f"⚠️ 선택한 상품 **[{del_row['cloth_id']}] {del_row['cloth_name']}** ({del_row['color']} / {del_row['size']})을(를) 정말 삭제하시겠습니까? 삭제 후 복구할 수 없습니다.")
        confirm_check = st.checkbox("위 내용을 확인했으며 영구 삭제에 동의합니다.")

        if st.button("삭제하기", type="primary", disabled=not confirm_check):
            run_query("DELETE FROM clothes WHERE cloth_id = ?", (int(del_id),))
            st.success(f"🗑️ 상품 [{del_id}] '{del_row['cloth_name']}'이(가) 삭제되었습니다.")
            st.rerun()

# ---------------------------------------------------------
# 5. 카테고리 및 공급업체 조회/추가 (1:N 부모 테이블 확인용)
# ---------------------------------------------------------
elif menu == "🏷️ 카테고리/공급처 관리":
    st.subheader("🏷️ 카테고리 및 공급업체 테이블 현황 (1:N 부모 테이블)")
    c1, c2 = st.columns(2)
    with c1:
        st.markdown("#### 카테고리 목록 (`categories`)")
        st.dataframe(run_query("SELECT * FROM categories", fetch=True), use_container_width=True, hide_index=True)
        with st.form("add_cat"):
            cname = st.text_input("새 카테고리명")
            cdesc = st.text_input("설명")
            if st.form_submit_button("카테고리 추가"):
                if cname.strip():
                    try:
                        run_query("INSERT INTO categories (category_name, description) VALUES (?, ?)", (cname.strip(), cdesc.strip()))
                        st.success("카테고리가 추가되었습니다.")
                        st.rerun()
                    except Exception as e:
                        st.error(f"등록 오류 (중복 등): {e}")
    with c2:
        st.markdown("#### 공급업체 목록 (`suppliers`)")
        st.dataframe(run_query("SELECT * FROM suppliers", fetch=True), use_container_width=True, hide_index=True)
        with st.form("add_sup"):
            sname = st.text_input("새 공급업체명")
            sphone = st.text_input("연락처")
            sloc = st.text_input("소재지")
            if st.form_submit_button("공급업체 추가"):
                if sname.strip():
                    run_query("INSERT INTO suppliers (supplier_name, contact_phone, location) VALUES (?, ?, ?)", (sname.strip(), sphone.strip(), sloc.strip()))
                    st.success("공급업체가 추가되었습니다.")
                    st.rerun()
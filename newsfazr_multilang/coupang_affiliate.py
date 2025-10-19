# coupang_affiliate.py - 쿠팡 어필리에이트 링크 생성

class CoupangAffiliate:
    """
    뉴스 카테고리에 맞는 쿠팡 어필리에이트 링크 자동 생성
    """

    def __init__(self, partner_id, tracking_code):
        """
        초기화

        Args:
            partner_id (str): 쿠팡 파트너 ID (예: 932002)
            tracking_code (str): 쿠팡 추적 코드 (예: AF9676589)
        """
        self.partner_id = partner_id
        self.tracking_code = tracking_code

        # 쿠팡 카테고리 정보
        self.coupang_categories = {
            # IT/가전
            'electronics': {
                'name': '전자기기',
                'category_id': '179802',  # 휴대폰/태블릿
                'button': '📱 최신 IT 제품 보기'
            },
            'computer': {
                'name': '컴퓨터',
                'category_id': '195180',
                'button': '💻 컴퓨터/주변기기 보기'
            },

            # 도서
            'books': {
                'name': '도서',
                'category_id': '196803',
                'button': '📚 베스트셀러 도서 보기'
            },

            # 생활/건강
            'health': {
                'name': '건강식품',
                'category_id': '194276',
                'button': '💊 건강식품 특가 보기'
            },
            'kitchen': {
                'name': '주방용품',
                'category_id': '395194',
                'button': '🍳 주방용품 보기'
            },

            # 패션/뷰티
            'fashion': {
                'name': '패션의류',
                'category_id': '393815',
                'button': '👔 패션 신상품 보기'
            },
            'beauty': {
                'name': '뷰티',
                'category_id': '176522',
                'button': '💄 뷰티 제품 보기'
            },

            # 여행/스포츠
            'travel': {
                'name': '여행용품',
                'category_id': '393766',
                'button': '✈️ 여행용품 특가'
            },
            'sports': {
                'name': '스포츠',
                'category_id': '193618',
                'button': '⚽ 스포츠용품 보기'
            },

            # 식품
            'food': {
                'name': '식품',
                'category_id': '194280',
                'button': '🍱 식품 특가 보기'
            },

            # 기본 (로켓배송)
            'rocket': {
                'name': '로켓배송',
                'category_id': '0',  # 메인 로켓배송
                'button': '🚀 쿠팡 로켓배송 특가'
            }
        }

        # 뉴스 카테고리 → 쿠팡 카테고리 매핑 (각 3개씩)
        self.news_category_mapping = {
            'technology': ['electronics', 'computer', 'rocket'],
            'entertainment': ['fashion', 'beauty', 'books'],  # 엔터는 패션/뷰티 먼저
            'sports': ['sports', 'health', 'food'],
            'business': ['rocket', 'electronics', 'books'],
            'health': ['health', 'food', 'sports'],
            'science': ['books', 'electronics', 'health'],
            'politics': ['rocket', 'books', 'food'],
            'general': ['fashion', 'beauty', 'books']  # general도 패션/뷰티/도서로 변경
        }

        # 제목 키워드 기반 매칭 (우선순위 높음)
        self.keyword_mapping = {
            # IT/전자
            '갤럭시': 'electronics',
            '아이폰': 'electronics',
            '스마트폰': 'electronics',
            '노트북': 'computer',
            '컴퓨터': 'computer',
            'IT': 'electronics',
            '삼성': 'electronics',
            'LG': 'electronics',
            '애플': 'electronics',
            '전자제품': 'electronics',
            'IT기기': 'electronics',

            # 도서
            '책': 'books',
            '도서': 'books',
            '베스트셀러': 'books',
            '출판': 'books',
            '작가': 'books',
            '소설': 'books',
            '에세이': 'books',

            # 엔터테인먼트
            '드라마': 'books',  # 드라마 OST, 대본집 등
            '영화': 'books',
            '배우': 'fashion',
            '가수': 'fashion',
            '아이돌': 'fashion',
            '연예': 'fashion',
            'K-POP': 'fashion',
            'BTS': 'fashion',
            '블랙핑크': 'fashion',

            # 패션/뷰티
            '패션': 'fashion',
            '의류': 'fashion',
            '화장품': 'beauty',
            '뷰티': 'beauty',
            '스킨케어': 'beauty',
            '메이크업': 'beauty',
            '럭스': 'beauty',

            # 건강/식품
            '건강': 'health',
            '영양제': 'health',
            '다이어트': 'health',
            '음식': 'food',
            '식품': 'food',
            '요리': 'kitchen',
            '로켓프레시': 'food',
            '셰프': 'food',
            '셰프초이스': 'food',
            '구이': 'food',
            '도드람한돈': 'food',

            # 스포츠
            '운동': 'sports',
            '헬스': 'sports',
            '축구': 'sports',
            '야구': 'sports',
            '나이키': 'sports',
            '호카': 'sports',
            '아디다스': 'sports',
            '골프': 'sports',
            '볼빅': 'sports',
            '까스텔바작': 'sports',
            '스릭슨': 'sports',
            '아놀드파마': 'sports',

            # 여행
            '여행': 'travel',
            '호텔': 'travel',
            '관광': 'travel',
            '비행기': 'travel',
            '티켓': 'travel',
            '국내여행': 'travel',
            '투어': 'travel'
        }

    def create_category_link(self, category_id):
        """
        쿠팡 검색 링크 생성 (쿠팡은 카테고리 딥링크 미지원)

        Args:
            category_id (str): 쿠팡 카테고리 ID

        Returns:
            str: 검색 기반 파트너스 링크
        """
        # 카테고리별 다양한 검색 키워드 (랜덤 선택)
        search_keywords = {
            '0': ['로켓배송', '인기상품', '베스트', '특가'],
            '179802': ['갤럭시', '아이폰', '스마트폰', '이어폰', '충전기', '전자제품', 'IT기기'],
            '195180': ['노트북', '키보드', '마우스', '모니터', 'SSD'],
            '196803': ['베스트셀러', '신간', '소설', '자기계발', '에세이'],
            '194276': ['영양제', '비타민', '오메가3', '유산균', '건강식품'],
            '395194': ['프라이팬', '냄비', '식칼', '주방용품', '조리도구'],
            '393815': ['의류', '티셔츠', '청바지', '트레이닝복', '후드', '패션'],
            '176522': ['립스틱', '화장품', '스킨케어', '선크림', '마스크팩', '럭스'],
            '393766': ['캐리어', '여행가방', '백팩', '크로스백', '파우치', '국내여행', '투어'],
            '193618': ['운동용품', '요가매트', '덤벨', '헬스용품', '러닝화', '나이키', '호카', '아디다스', '골프', '볼빅', '까스텔바작', '스릭슨', '아놀드파마'],
            '194280': ['간식', '과자', '견과류', '음료', '커피', '로켓프레시', '셰프초이스', '구이', '도드람한돈']
        }

        # 키워드 리스트에서 랜덤 선택
        import random
        keyword_list = search_keywords.get(category_id, ['인기상품'])
        keyword = random.choice(keyword_list)

        # 쿠팡 검색 URL (파트너스 추적 가능)
        search_url = f"https://www.coupang.com/np/search?component=&q={keyword}&channel=user"

        # 파트너스 추적 파라미터 추가
        link = f"{search_url}&lptag={self.tracking_code}&subid=newsfazr_{category_id}"

        return link

    def detect_categories_from_title(self, news_title):
        """
        뉴스 제목에서 키워드로 쿠팡 카테고리 감지

        Args:
            news_title (str): 뉴스 제목

        Returns:
            list: 감지된 쿠팡 카테고리 키 목록
        """
        title_lower = news_title.lower()
        matched = []

        for keyword, category in self.keyword_mapping.items():
            if keyword.lower() in title_lower:
                if category not in matched:
                    matched.append(category)

        return matched

    def get_coupang_categories(self, news_category, news_title):
        """
        뉴스 카테고리와 제목을 기반으로 쿠팡 카테고리 3개 선택

        Args:
            news_category (str): 뉴스 카테고리 (business, technology 등)
            news_title (str): 뉴스 제목

        Returns:
            list: 쿠팡 카테고리 키 3개 리스트
        """
        # 1. 제목에서 키워드 매칭 시도
        keyword_matched = self.detect_categories_from_title(news_title)

        # 2. 뉴스 카테고리 기본 매핑 가져오기
        default_categories = self.news_category_mapping.get(
            news_category,
            self.news_category_mapping['general']
        )

        # 3. 키워드 매칭 우선 + 기본 매핑으로 채우기
        result = []

        # 키워드 매칭된 것 먼저 추가
        for cat in keyword_matched:
            if cat not in result:
                result.append(cat)
            if len(result) >= 3:
                break

        # 부족하면 기본 매핑에서 채우기
        for cat in default_categories:
            if cat not in result:
                result.append(cat)
            if len(result) >= 3:
                break

        # 여전히 부족하면 로켓배송 추가
        while len(result) < 3:
            if 'rocket' not in result:
                result.append('rocket')
            else:
                result.append('electronics')

        return result[:3]

    def generate_links(self, news_category, news_title):
        """
        뉴스에 맞는 쿠팡 링크 3개 생성

        Args:
            news_category (str): 뉴스 카테고리
            news_title (str): 뉴스 제목

        Returns:
            list: 링크 정보 딕셔너리 리스트 (text, url, category)
        """
        coupang_cats = self.get_coupang_categories(news_category, news_title)

        links = []
        for cat_key in coupang_cats:
            cat_info = self.coupang_categories[cat_key]
            links.append({
                'text': cat_info['button'],
                'url': self.create_category_link(cat_info['category_id']),
                'category': cat_info['name']
            })

        return links

    def create_html(self, news_category, news_title):
        """
        쿠팡 링크 HTML 버튼 생성

        Args:
            news_category (str): 뉴스 카테고리
            news_title (str): 뉴스 제목

        Returns:
            str: HTML 코드
        """
        links = self.generate_links(news_category, news_title)

        html = '''
        <hr style="margin: 30px 0;" />
        <div class="coupang-links" style="background:#f8f9fa; padding:25px; margin:30px 0; border-radius:10px; border:2px solid #e9ecef;">
            <h4 style="margin-top:0; color:#495057; font-size:18px; text-align:center;">
                🛍️ 관련 상품 추천
            </h4>
            <div style="display:flex; flex-direction:column; gap:12px; margin-top:15px;">
'''

        for link in links:
            html += f'<a href="{link["url"]}" target="_blank" rel="nofollow noopener" style="display:block; background:#005EE9; color:white; text-decoration:none; padding:10px; border-radius:5px; font-weight:600; text-align:center; margin:8px 0;">{link["text"]}</a>\n'

        html += '''
            </div>
            <p style="margin:15px 0 0 0; font-size:11px; color:#868e96; text-align:center; line-height:1.5;">
                ⓘ 이 포스팅은 쿠팡 파트너스 활동의 일환으로, 이에 따른 일정액의 수수료를 제공받습니다.
            </p>
        </div>
        '''

        return html

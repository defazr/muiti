# rss_news_api.py - RSS 피드 기반 뉴스 수집
import requests
import logging
from datetime import datetime, timedelta
from typing import List, Dict
import time
from bs4 import BeautifulSoup
from selenium import webdriver
from selenium.webdriver.chrome.service import Service
from selenium.webdriver.chrome.options import Options
from selenium.webdriver.common.by import By
from selenium.webdriver.support.ui import WebDriverWait
from selenium.webdriver.support import expected_conditions as EC
from selenium.common.exceptions import TimeoutException, NoSuchElementException

logger = logging.getLogger("RSSNewsAPI")

class RSSNewsAPI:
    """한국 연예뉴스 크롤러 (Nate 뉴스 기반)"""

    def __init__(self):
        """뉴스 소스 URL 설정"""
        logger.info("RSS 뉴스 API 초기화 완료")

    def get_nate_entertainment_news(self, limit=30) -> List[Dict]:
        """
        Nate 연예뉴스를 크롤링하여 가져오기 (페이지네이션 지원)

        Args:
            limit (int): 가져올 뉴스 개수

        Returns:
            List[Dict]: 뉴스 기사 목록
        """
        try:
            headers = {
                "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36"
            }

            articles = []
            # 페이지별로 크롤링 (페이지당 10개씩)
            pages_needed = (limit + 9) // 10  # 올림 계산

            for page in range(1, pages_needed + 1):
                url = f"https://news.nate.com/ent?page={page}"

                logger.info(f"Nate 연예뉴스 크롤링 시작 (페이지 {page}): {url}")
                response = requests.get(url, headers=headers, timeout=15)
                response.raise_for_status()

                soup = BeautifulSoup(response.content, 'html.parser')

                # Nate 뉴스 목록 추출
                news_items = soup.find_all('div', class_='mlt01')

                for item in news_items:
                    try:
                        # 제목과 링크 추출
                        link_elem = item.find('a')
                        if not link_elem:
                            continue

                        title = link_elem.get_text(strip=True)
                        url = link_elem.get('href', '')

                        # URL 정규화
                        if url:
                            # 프로토콜 상대 URL (//로 시작)
                            if url.startswith('//'):
                                url = 'https:' + url
                            # 이미 절대 경로인 경우 그대로 사용
                            elif url.startswith('http'):
                                pass
                            # 상대 경로인 경우 절대 경로로 변환
                            elif url.startswith('/'):
                                url = 'https://news.nate.com' + url
                            else:
                                url = 'https://news.nate.com/' + url

                        # 이미지 추출 (원본 크기로 변경)
                        img_elem = item.find('img')
                        thumbnail = img_elem.get('src', '') if img_elem else ''
                        if thumbnail:
                            # 썸네일 URL을 원본 이미지 URL로 변환
                            # 예: //thumbnews.nateimg.co.kr/news90///news.nateimg.co.kr/orgImg/...
                            # -> //news.nateimg.co.kr/orgImg/...
                            if '///news.nateimg.co.kr/orgImg/' in thumbnail:
                                thumbnail = '//' + thumbnail.split('///')[1]  # // + orgImg 부분
                            elif '//thumbnews.nateimg.co.kr/news' in thumbnail:
                                # 다른 패턴도 처리
                                thumbnail = thumbnail.replace('//thumbnews.nateimg.co.kr/news90/', '//')
                                thumbnail = thumbnail.replace('//thumbnews.nateimg.co.kr/news120/', '//')

                            # 프로토콜 추가
                            if thumbnail.startswith('//'):
                                thumbnail = 'https:' + thumbnail
                            elif not thumbnail.startswith('http'):
                                thumbnail = 'https://news.nate.com/' + thumbnail

                        # 요약 추출
                        summary_elem = item.find('p', class_='lead')
                        if not summary_elem:
                            summary_elem = item.find('div', class_='lead')
                        summary = summary_elem.get_text(strip=True) if summary_elem else ''

                        if title and url:
                            articles.append({
                                "title": title,
                                "url": url,
                                "excerpt": summary,
                                "thumbnail": thumbnail,
                                "publisher": {"name": "Nate News", "url": "https://news.nate.com"},
                                "date": datetime.now().isoformat(),
                                "source_api": "nate_rss"
                            })

                    except Exception as e:
                        logger.warning(f"기사 파싱 실패: {e}")
                        continue

                # 페이지 간 요청 간격 (랜덤 지연 추가)
                if page < pages_needed:
                    import random
                    delay = random.uniform(2.0, 3.0)  # 2~3초 랜덤 대기
                    time.sleep(delay)

            logger.info(f"Nate에서 {len(articles)}개 뉴스 수집 완료")
            return articles[:limit]

        except Exception as e:
            logger.error(f"Nate 연예뉴스 크롤링 실패: {e}")
            return []

    def get_naver_entertainment_news(self, limit=30) -> List[Dict]:
        """
        Naver 연예뉴스를 셀레니움으로 크롤링하여 가져오기 (news_scraper.py 패턴 적용)

        Args:
            limit (int): 가져올 뉴스 개수

        Returns:
            List[Dict]: 뉴스 기사 목록
        """
        driver = None
        try:
            # Chrome 옵션 설정 (news_scraper.py 패턴)
            chrome_options = Options()
            chrome_options.add_argument('--headless=new')  # 새로운 헤드리스 모드
            chrome_options.add_argument('--no-sandbox')
            chrome_options.add_argument('--disable-dev-shm-usage')
            chrome_options.add_argument('--disable-gpu')
            chrome_options.add_argument('--window-size=1920,1080')
            chrome_options.add_argument('user-agent=Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36')

            # WebDriver 초기화 (Service 사용)
            try:
                service = Service('/opt/homebrew/bin/chromedriver')
                driver = webdriver.Chrome(service=service, options=chrome_options)
            except:
                # 폴백: Service 없이 시도
                driver = webdriver.Chrome(options=chrome_options)

            wait = WebDriverWait(driver, 15)
            url = "https://entertain.naver.com/now"

            logger.info(f"Naver 연예뉴스 크롤링 시작 (Selenium): {url}")
            driver.get(url)

            # 페이지 로딩 대기
            time.sleep(6)

            # 더 많은 기사를 위해 스크롤
            if limit > 10:
                logger.info(f"{limit}개 요청 - 페이지 스크롤로 더 많은 기사 로드")
                for _ in range(3):
                    driver.execute_script("window.scrollTo(0, document.body.scrollHeight);")
                    time.sleep(2)

            articles = []

            # 실제 Naver 구조 기반 셀렉터 (HTML 디버그 분석 결과)
            article_selectors = [
                "li.NewsItem_news_item__fhEmd",        # 2025년 10월 실제 구조 (확인됨!)
                "li[class*='NewsItem']",                # NewsItem으로 시작하는 li
                "div.fds-news-item-list-tab",           # 폴백: 이전 구조
                "div.UD3s7I8expz3WkwQ004B",             # 폴백: Fender 구조
                "li",                                   # 폴백: 모든 li
            ]

            article_containers = []
            for selector in article_selectors:
                article_containers = driver.find_elements(By.CSS_SELECTOR, selector)
                if article_containers and len(article_containers) > 10:  # 최소 10개 이상
                    logger.info(f"✅ 셀렉터 '{selector}'로 {len(article_containers)}개 컨테이너 발견")
                    break

            if not article_containers:
                logger.warning("기사를 찾을 수 없습니다. HTML 디버그 파일 생성 중...")
                with open('debug_naver_news.html', 'w', encoding='utf-8') as f:
                    f.write(driver.page_source)
                return []

            logger.info(f"총 {len(article_containers)}개 기사 컨테이너 발견 (요청: {limit}개)")

            # 기사 추출 (news_scraper.py 패턴)
            for idx, article in enumerate(article_containers[:limit * 2]):  # 여유있게 2배 수집
                if len(articles) >= limit:
                    break

                try:
                    # 제목과 링크 - 실제 Naver 구조 기반
                    title = ""
                    link = ""

                    # 실제 구조: a.NewsItem_link_news__tD7x3
                    link_selectors = [
                        "a.NewsItem_link_news__tD7x3",                                 # 2025년 10월 실제 구조 (확인됨!)
                        "a[class*='NewsItem_link']",                                    # NewsItem_link로 시작하는 a
                        "a[href*='m.entertain.naver.com']",                            # Naver 엔터테인먼트 링크
                        "a[href*='entertain.naver.com']",                              # 일반 Naver 엔터테인먼트
                        "a[href]",                                                     # 폴백: 모든 링크
                    ]

                    for ls in link_selectors:
                        try:
                            link_elem = article.find_element(By.CSS_SELECTOR, ls)
                            link = link_elem.get_attribute("href")
                            title = link_elem.text.strip()

                            if title and link and len(title) >= 10:
                                break
                        except NoSuchElementException:
                            continue

                    if not title or len(title) < 10:
                        continue

                    if not link or link == '#' or 'javascript:' in link:
                        continue

                    # URL 정규화
                    if not link.startswith('http'):
                        if link.startswith('/'):
                            link = 'https://entertain.naver.com' + link
                        else:
                            continue

                    # 중복 제거
                    if any(article['url'] == link for article in articles):
                        continue

                    # 요약문 - 여러 셀렉터 폴백
                    summary = ""
                    summary_selectors = [
                        "span.sds-comps-text-type-body1",
                        "a.FjBRTctuqWS2eKL1WjyV span",
                        "div.news_dsc",
                        "p.desc",
                        "div.summary",
                    ]

                    for ss in summary_selectors:
                        try:
                            summary_elem = article.find_element(By.CSS_SELECTOR, ss)
                            summary = summary_elem.text.strip()
                            if summary:
                                break
                        except NoSuchElementException:
                            continue

                    # 썸네일 - 여러 셀렉터 폴백
                    thumbnail = ""
                    try:
                        img = article.find_element(By.CSS_SELECTOR, "img")
                        thumbnail = img.get_attribute("src") or img.get_attribute("data-src") or ""
                    except NoSuchElementException:
                        pass

                    articles.append({
                        "title": title,
                        "url": link,
                        "excerpt": summary or "",
                        "thumbnail": thumbnail,
                        "publisher": {"name": "Naver News", "url": "https://entertain.naver.com"},
                        "date": datetime.now().isoformat(),
                        "source_api": "naver_rss"
                    })

                    logger.info(f"✅ Naver 기사 {len(articles)} 수집: {title[:40]}...")

                except Exception as e:
                    logger.warning(f"Naver 기사 {idx+1} 추출 오류: {e}")
                    continue

            logger.info(f"🎉 Naver에서 {len(articles)}개 뉴스 수집 완료")
            return articles[:limit]

        except Exception as e:
            logger.error(f"Naver 연예뉴스 크롤링 실패: {e}")
            import traceback
            logger.error(traceback.format_exc())
            return []
        finally:
            if driver:
                driver.quit()

    def get_daum_v_entertainment_news(self, limit=30) -> List[Dict]:
        """
        Daum v.daum.net 연예뉴스를 셀레니움으로 크롤링하여 가져오기 (news_scraper.py 패턴 적용)

        Args:
            limit (int): 가져올 뉴스 개수

        Returns:
            List[Dict]: 뉴스 기사 목록
        """
        driver = None
        try:
            # Chrome 옵션 설정 (news_scraper.py 패턴)
            chrome_options = Options()
            chrome_options.add_argument('--headless=new')  # 새로운 헤드리스 모드
            chrome_options.add_argument('--no-sandbox')
            chrome_options.add_argument('--disable-dev-shm-usage')
            chrome_options.add_argument('--disable-gpu')
            chrome_options.add_argument('--window-size=1920,1080')
            chrome_options.add_argument('user-agent=Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36')

            # WebDriver 초기화 (Service 사용)
            try:
                service = Service('/opt/homebrew/bin/chromedriver')
                driver = webdriver.Chrome(service=service, options=chrome_options)
            except:
                # 폴백: Service 없이 시도
                driver = webdriver.Chrome(options=chrome_options)

            wait = WebDriverWait(driver, 15)
            url = "https://v.daum.net/v/entertain"

            logger.info(f"Daum 연예뉴스 크롤링 시작 (Selenium): {url}")
            driver.get(url)

            # 페이지 로딩 대기 (Daum은 느려서 더 길게)
            time.sleep(7)

            # 더 많은 기사를 위해 스크롤
            if limit > 10:
                logger.info(f"{limit}개 요청 - 페이지 스크롤로 더 많은 기사 로드")
                for _ in range(3):
                    driver.execute_script("window.scrollTo(0, document.body.scrollHeight);")
                    time.sleep(2)

            articles = []

            # 여러 CSS 셀렉터 패턴 시도 (news_scraper.py 패턴)
            article_selectors = [
                "div.item_mainnews",                   # Daum 메인뉴스 아이템
                "li.item_article",                     # 기사 리스트 아이템
                "div.cont_thumb",                      # 썸네일 포함 컨테이너
                "div.news_item",                       # 뉴스 아이템
                "article",                             # 일반 article 태그
                "li",                                  # 일반 li 태그
            ]

            article_containers = []
            for selector in article_selectors:
                article_containers = driver.find_elements(By.CSS_SELECTOR, selector)
                if article_containers and len(article_containers) > 5:  # 최소 5개 이상
                    logger.info(f"셀렉터 '{selector}'로 {len(article_containers)}개 컨테이너 발견")
                    break

            if not article_containers:
                logger.warning("기사를 찾을 수 없습니다. HTML 디버그 파일 생성 중...")
                with open('debug_daum_news.html', 'w', encoding='utf-8') as f:
                    f.write(driver.page_source)
                return []

            logger.info(f"총 {len(article_containers)}개 기사 컨테이너 발견 (요청: {limit}개)")

            # 기사 추출 (news_scraper.py 패턴)
            for idx, article in enumerate(article_containers[:limit * 2]):  # 여유있게 2배 수집
                if len(articles) >= limit:
                    break

                try:
                    # 제목과 링크 - 여러 셀렉터 폴백
                    title = ""
                    link = ""

                    title_selectors = [
                        "strong.tit_mainnews",                    # Daum 메인뉴스 제목
                        "a.link_txt strong",                      # 링크 안의 strong
                        "strong.tit_g",                           # 일반 제목
                        "a.link_txt",                             # 링크 텍스트
                        "strong",                                 # 일반 strong
                        "a[href*='v.daum.net']",                  # Daum 뉴스 링크
                    ]

                    for ts in title_selectors:
                        try:
                            title_elem = article.find_element(By.CSS_SELECTOR, ts)
                            title = title_elem.text.strip()

                            # XPath로 부모 a 태그 찾기
                            if 'strong' in ts and 'a' not in ts:
                                try:
                                    link_elem = title_elem.find_element(By.XPATH, "./ancestor::a")
                                    link = link_elem.get_attribute("href")
                                except:
                                    # 폴백: 가장 가까운 a 태그 찾기
                                    try:
                                        link_elem = article.find_element(By.CSS_SELECTOR, "a[href]")
                                        link = link_elem.get_attribute("href")
                                    except:
                                        pass
                            else:
                                link = title_elem.get_attribute("href")

                            if title and link:
                                break
                        except NoSuchElementException:
                            continue

                    if not title or len(title) < 10:
                        continue

                    if not link or link == '#' or 'javascript:' in link:
                        continue

                    # 절대 경로 URL만 수집
                    if not link.startswith('http'):
                        continue

                    # 중복 제거
                    if any(article['url'] == link for article in articles):
                        continue

                    # 요약문 - 여러 셀렉터 폴백
                    summary = ""
                    summary_selectors = [
                        "p.desc_txt",
                        "div.cont_txt",
                        "p.summary",
                        "div.desc",
                        "p",
                    ]

                    for ss in summary_selectors:
                        try:
                            summary_elem = article.find_element(By.CSS_SELECTOR, ss)
                            summary = summary_elem.text.strip()
                            if summary and len(summary) > 10:
                                break
                        except NoSuchElementException:
                            continue

                    # 썸네일 - 여러 셀렉터 폴백
                    thumbnail = ""
                    try:
                        img = article.find_element(By.CSS_SELECTOR, "img")
                        thumbnail = img.get_attribute("src") or img.get_attribute("data-src") or ""
                    except NoSuchElementException:
                        pass

                    articles.append({
                        "title": title,
                        "url": link,
                        "excerpt": summary or "",
                        "thumbnail": thumbnail,
                        "publisher": {"name": "Daum News", "url": "https://v.daum.net"},
                        "date": datetime.now().isoformat(),
                        "source_api": "daum_rss"
                    })

                    logger.info(f"✅ Daum 기사 {len(articles)} 수집: {title[:40]}...")

                except Exception as e:
                    logger.warning(f"Daum 기사 {idx+1} 추출 오류: {e}")
                    continue

            logger.info(f"🎉 Daum에서 {len(articles)}개 뉴스 수집 완료")
            return articles[:limit]

        except Exception as e:
            logger.error(f"Daum 연예뉴스 크롤링 실패: {e}")
            import traceback
            logger.error(traceback.format_exc())
            return []
        finally:
            if driver:
                driver.quit()

    def get_trending_news(self, limit=30, sources=['nate', 'naver', 'daum']) -> List[Dict]:
        """
        뉴스 소스에서 뉴스를 수집 (Nate + Naver + Daum)

        Args:
            limit (int): 가져올 뉴스 총 개수
            sources (list): 사용할 뉴스 소스 목록 ['nate', 'naver', 'daum']

        Returns:
            List[Dict]: 뉴스 기사 목록
        """
        all_articles = []

        # Nate만 사용 (안정적이고 빠름)
        # Daum: 차단됨, Naver: Nate와 중복 많음

        logger.info(f"Nate에서 {limit}개 뉴스 수집 시작...")
        all_articles = self.get_nate_entertainment_news(limit)
        logger.info(f"Nate: {len(all_articles)}개 수집 완료")

        logger.info(f"총 {len(all_articles)}개 뉴스 수집 완료 (Nate)")

        return all_articles[:limit]


def test_rss_api():
    """RSS API 테스트"""
    print("\n=== RSS 뉴스 API 테스트 ===\n")

    api = RSSNewsAPI()

    # 뉴스 가져오기
    print("\n[연예뉴스 가져오기]")
    news = api.get_trending_news(limit=10)

    print(f"\n총 {len(news)}개 뉴스 수집됨:\n")
    for i, article in enumerate(news, 1):
        print(f"{i}. {article['title']}")
        print(f"   출처: {article['publisher']['name']}")
        print(f"   URL: {article['url'][:80]}...")
        if article.get('excerpt'):
            print(f"   요약: {article['excerpt'][:100]}...")
        print()


if __name__ == "__main__":
    # 로깅 설정
    logging.basicConfig(
        level=logging.INFO,
        format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
    )

    test_rss_api()

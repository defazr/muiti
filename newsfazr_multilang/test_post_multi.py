#!/usr/bin/env python3
# test_post_multi.py - 다국어 뉴스 테스트 포스팅 스크립트

import sys
import logging

# 로컬 모듈 불러오기
try:
    import config_multi as config
    from news_automation_multi import MultilangNewsAutomation
except ImportError as e:
    print(f"모듈 가져오기 실패: {e}")
    sys.exit(1)

# 간단한 로깅 설정
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger("TestPostMulti")


def main():
    """테스트 포스팅 - 1개 기사만 즉시 게시"""
    print("=" * 60)
    print("🧪 다국어 뉴스 테스트 포스팅 시작")
    print("=" * 60)

    try:
        # 자동화 인스턴스 생성
        automation = MultilangNewsAutomation()

        # 활성화된 국가 확인
        active_countries = [code for code, cfg in config.COUNTRIES.items() if cfg['enabled']]

        if not active_countries:
            print("❌ 활성화된 국가가 없습니다.")
            print("💡 config_multi.py에서 국가를 활성화하세요.")
            return

        print(f"\n✅ 활성화된 국가: {', '.join(active_countries)}")

        # 첫 번째 활성화된 국가 선택
        country_code = active_countries[0]
        country_config = config.COUNTRIES[country_code]

        print(f"\n📍 테스트 국가: {country_config['name']} ({country_code})")
        print(f"🌐 WordPress: {country_config['wordpress_url']}")
        print(f"🗣️  언어: {country_config['language']}")

        # 뉴스 가져오기 (한국 K-POP/연예 뉴스)
        print("\n📰 한국 K-POP/연예 뉴스 가져오는 중...")
        news_list = automation.news_api.get_trending_news(
            topic="entertainment",  # 연예/엔터테인먼트
            language="ko",  # 한국 뉴스
            limit=5
        )

        if not news_list:
            print("❌ 뉴스를 가져오지 못했습니다.")
            return

        print(f"✅ {len(news_list)}개의 뉴스를 가져왔습니다.")

        # 게시되지 않은 기사 찾기 + 한국 엔터테인먼트 뉴스 필터링
        new_articles = [
            article for article in news_list
            if article.get('url') not in automation.processed_urls[country_code]
            and automation.is_korean_entertainment_news(article)
        ]

        print(f"\n🔍 한국 K-POP/아이돌/드라마 필터링 후: {len(new_articles)}개")

        if not new_articles:
            print("⚠️  모든 기사가 이미 게시되었습니다.")
            print("💡 강제로 첫 번째 기사를 게시합니다 (테스트 모드).")
            article_to_post = news_list[0]
            # 테스트를 위해 processed_urls에서 제거
            url_to_remove = article_to_post.get('url')
            if url_to_remove in automation.processed_urls[country_code]:
                automation.processed_urls[country_code].remove(url_to_remove)
                print(f"🔓 URL을 처리 목록에서 제거했습니다.")
        else:
            article_to_post = new_articles[0]

        print(f"\n📝 게시할 기사: {article_to_post.get('title')}")
        print(f"🔗 URL: {article_to_post.get('url')}")
        print(f"\n🤖 Claude AI로 {country_config['language']}로 재작성 중...")
        print("⏳ 잠시만 기다려주세요... (약 10-20초 소요)")

        # 게시 (테스트 모드: 임시글로 저장)
        print("\n🚀 게시 중 (테스트 모드: 임시글)...")
        success = automation.publish_article(article_to_post, country_code, is_test=True)

        if success:
            print("\n" + "=" * 60)
            print("✅ 테스트 포스팅 성공!")
            print("=" * 60)
            print(f"🌐 사이트에서 확인: {country_config['wordpress_url']}")
            print(f"💰 이번 포스팅 예상 비용: 약 $0.01-0.02")
        else:
            print("\n❌ 테스트 포스팅 실패")
            print("💡 로그를 확인하세요.")

    except Exception as e:
        print(f"\n❌ 오류 발생: {e}")
        logger.exception("테스트 포스팅 중 오류:")
        sys.exit(1)


if __name__ == "__main__":
    main()

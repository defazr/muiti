# claude_api.py - Claude API 연동 모듈
import anthropic
import logging
from typing import Optional

logger = logging.getLogger("ClaudeAPI")


class ClaudeAPI:
    """Claude API 클라이언트"""

    def __init__(self, api_key: str, model: str = "claude-3-5-sonnet-20241022"):
        """
        Claude API 초기화

        Args:
            api_key (str): Claude API 키
            model (str): 사용할 모델 (기본: Claude 3.5 Sonnet)
        """
        self.client = anthropic.Anthropic(api_key=api_key)
        self.model = model
        logger.info(f"Claude API 초기화 완료 (모델: {model})")

    def rewrite_article(
        self,
        content: str,
        target_language: str,
        prompt_template: str,
        max_tokens: int = 2000,
        temperature: float = 0.7,
        model_settings: dict = None,
        title: str = "",
        publisher: str = "",
        category: str = "",
        focus_keyword: str = ""
    ) -> Optional[str]:
        """
        기사를 목표 언어로 블로그 스타일로 재작성

        Args:
            content (str): 원본 기사 내용
            target_language (str): 목표 언어 (예: "English", "Japanese")
            prompt_template (str): 프롬프트 템플릿
            max_tokens (int): 최대 토큰 수
            temperature (float): 창의성 (0.0 ~ 1.0)
            model_settings (dict): 모델별 설정 (target_words, focus_keyword_min)
            title (str): 기사 제목
            publisher (str): 출처
            category (str): 카테고리
            focus_keyword (str): SEO 포커스 키워드

        Returns:
            Optional[str]: 재작성된 내용, 실패 시 None
        """
        try:
            # 프롬프트 생성 (새로운 SEO 방식)
            format_params = {
                "title": title or content[:100],
                "publisher": publisher or "Unknown",
                "category": category or "News",
                "focus_keyword": focus_keyword or (title.split()[0] if title else "news"),
                "content": content,
                "language": target_language  # 제목 번역용 추가
            }

            prompt = prompt_template.format(**format_params)

            logger.info(f"{target_language}로 기사 재작성 시작 (포커스 키워드: {format_params['focus_keyword']})...")

            # Claude API 호출
            message = self.client.messages.create(
                model=self.model,
                max_tokens=max_tokens,
                temperature=temperature,
                messages=[
                    {"role": "user", "content": prompt}
                ]
            )

            # 응답 추출
            if message.content and len(message.content) > 0:
                rewritten_content = message.content[0].text

                # 토큰 사용량 로깅
                input_tokens = message.usage.input_tokens
                output_tokens = message.usage.output_tokens
                logger.info(
                    f"재작성 완료 (입력: {input_tokens} 토큰, "
                    f"출력: {output_tokens} 토큰, "
                    f"글자 수: {len(rewritten_content)})"
                )

                return rewritten_content
            else:
                logger.error("Claude API 응답이 비어있습니다.")
                return None

        except anthropic.APIError as e:
            logger.error(f"Claude API 오류: {e}")
            return None
        except Exception as e:
            logger.error(f"재작성 중 예상치 못한 오류: {e}")
            return None

    def estimate_cost(self, input_tokens: int, output_tokens: int) -> float:
        """
        API 사용 비용 추정 (Claude 3.5 Sonnet 기준)

        Args:
            input_tokens (int): 입력 토큰 수
            output_tokens (int): 출력 토큰 수

        Returns:
            float: 예상 비용 (USD)
        """
        # Claude 3.5 Sonnet 가격 (2024년 기준)
        INPUT_PRICE_PER_M = 3.00  # $3 per million tokens
        OUTPUT_PRICE_PER_M = 15.00  # $15 per million tokens

        input_cost = (input_tokens / 1_000_000) * INPUT_PRICE_PER_M
        output_cost = (output_tokens / 1_000_000) * OUTPUT_PRICE_PER_M

        total_cost = input_cost + output_cost
        return total_cost

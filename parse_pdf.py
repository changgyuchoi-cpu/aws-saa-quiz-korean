"""
PDF에서 AWS SAA-C03 연습문제를 추출하여 questions.json으로 저장합니다.
사용법: python parse_pdf.py
"""

import pdfplumber
import json
import re
import sys
import os

sys.stdout.reconfigure(encoding="utf-8")
sys.stderr.reconfigure(encoding="utf-8")

PDF_PATH = "SAA-C03_Examtopics_V20.35_KOR.pdf"
OUTPUT_PATH = "questions.json"


def extract_text(pdf_path):
    pages_text = []
    with pdfplumber.open(pdf_path) as pdf:
        total = len(pdf.pages)
        for i, page in enumerate(pdf.pages):
            text = page.extract_text()
            if text:
                pages_text.append(text)
            if (i + 1) % 100 == 0:
                print(f"  페이지 {i+1}/{total} 처리 중...")
    return "\n".join(pages_text)


# 해설 시작 마커: 설명:, 해설:, 설명1:, 해설2: 등 (번호 변형 포함)
EXPLANATION_MARKER = re.compile(r'(?:설명|해설)\d*\s*[:：]\s*')


def clean_explanation(raw: str) -> str:
    """Answer 뒤 텍스트에서 해설 본문만 추출·정리.

    - examtopics 토론 / AWS 문서 URL 제거 (PDF 줄바꿈으로 URL이 분리돼 있어도 처리)
    - 설명:/해설: 마커, 불릿(・) 제거
    - 줄바꿈/중복 공백을 단일 공백으로 정규화
    - 말미의 투표 잡음("오늘 A" 등) 제거
    """
    marker = EXPLANATION_MARKER.search(raw)
    if not marker:
        return ""

    text = raw[marker.start():]
    # 줄바꿈을 공백으로 합쳐 줄바꿈으로 끊긴 URL을 한 토큰으로 만든다
    text = re.sub(r'\s+', ' ', text).strip()
    # URL 제거: http(s):// 부터 다음 한글 문자(또는 끝) 직전까지
    text = re.sub(r'https?://[^가-힣]*', ' ', text)
    # 마커(설명1:, 해설:) 와 불릿 제거
    text = EXPLANATION_MARKER.sub(' ', text)
    text = text.replace('・', ' ')
    # 말미 투표 잡음 제거 (예: "오늘 A", "오늘 BC")
    text = re.sub(r'\s*오늘\s+[A-E,\s]+$', '', text)
    text = re.sub(r'\s+', ' ', text).strip()
    return text


def parse_questions(full_text):
    questions = []

    # Q1, Q2, ... 로 분리 (줄 처음에 나오는 Q+숫자)
    parts = re.split(r'\nQ(\d+)\n', full_text)
    # parts: [header, num, body, num, body, ...]

    for i in range(1, len(parts), 2):
        q_num = int(parts[i])
        content = parts[i + 1] if i + 1 < len(parts) else ""

        # Answer: 첫 번째 등장만 사용 (설명문 안에도 Answer가 있을 수 있음)
        answer_match = re.search(r'Answer:\s*([A-E](?:[,\s]+[A-E])*)', content)
        if not answer_match:
            continue

        answer_str = answer_match.group(1)
        correct_answers = sorted(set(re.findall(r'[A-E]', answer_str)))

        # Answer 뒤 텍스트 → 해설로 추출
        explanation = clean_explanation(content[answer_match.end():])

        # Answer 앞부분만 파싱 (설명 제외)
        body = content[: answer_match.start()]

        # 복수 정답 여부
        is_multiple = bool(re.search(r'[23]가지', body))

        # 선택지 위치 찾기: 줄 시작에서 A. B. C. D. E. 패턴
        choice_re = re.compile(r'\n([A-E])\. ')
        choice_matches = list(choice_re.finditer(body))

        if not choice_matches:
            continue

        # 문제 본문 = 첫 선택지 이전 텍스트
        q_text = body[: choice_matches[0].start()].strip()

        # 각 선택지 텍스트 추출
        choices = {}
        for j, match in enumerate(choice_matches):
            letter = match.group(1)
            start = match.end()
            end = choice_matches[j + 1].start() if j + 1 < len(choice_matches) else len(body)
            choice_text = body[start:end].strip()
            # 줄바꿈을 공백으로 정리
            choice_text = re.sub(r'\s+', ' ', choice_text)
            choices[letter] = choice_text

        q_text = re.sub(r'\s+', ' ', q_text)

        questions.append({
            "number": q_num,
            "question": q_text,
            "choices": choices,
            "answers": correct_answers,
            "multiple": is_multiple,
            "explanation": explanation,
        })

    return questions


def main():
    if not os.path.exists(PDF_PATH):
        print(f"오류: {PDF_PATH} 파일을 찾을 수 없습니다.")
        sys.exit(1)

    print(f"PDF 텍스트 추출 중: {PDF_PATH}")
    full_text = extract_text(PDF_PATH)
    print(f"  총 텍스트 길이: {len(full_text):,} 글자")

    print("문제 파싱 중...")
    questions = parse_questions(full_text)
    print(f"  총 {len(questions)}개 문제 추출 완료")

    if not questions:
        print("오류: 문제를 찾지 못했습니다. PDF 형식을 확인하세요.")
        sys.exit(1)

    # 파싱 결과 샘플 출력
    sample = questions[0]
    print(f"\n[샘플 Q{sample['number']}]")
    print(f"  문제: {sample['question'][:80]}...")
    print(f"  선택지: {list(sample['choices'].keys())}")
    print(f"  정답: {sample['answers']}")
    print(f"  복수정답: {sample['multiple']}")

    with open(OUTPUT_PATH, "w", encoding="utf-8") as f:
        json.dump(questions, f, ensure_ascii=False, indent=2)

    print(f"\n저장 완료: {OUTPUT_PATH} ({len(questions)}문제)")


if __name__ == "__main__":
    main()

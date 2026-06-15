"""
AWS SAA-C03 터미널 퀴즈 앱
사용법:
  python quiz.py                # 처음부터 순서대로
  python quiz.py --random       # 랜덤 순서
  python quiz.py --start 100    # 100번 문제부터
  python quiz.py --range 1 50   # 1~50번 문제만
  python quiz.py --retry        # 이전에 틀린 문제만
  python quiz.py --count 20     # 최대 20문제
"""

import json
import os
import re
import sys
import random
import argparse

sys.stdout.reconfigure(encoding="utf-8")
sys.stderr.reconfigure(encoding="utf-8")

from rich.console import Console
from rich.panel import Panel
from rich.table import Table
from rich.text import Text
from rich.rule import Rule
from rich import box
import questionary
from questionary import Style

QUESTIONS_PATH = "questions.json"
WRONG_LOG_PATH = "wrong_answers.json"

console = Console()

QUIZ_STYLE = Style([
    ("qmark",        "fg:#00d7ff bold"),
    ("question",     "fg:#ffffff bold"),
    ("pointer",      "fg:#00d7ff bold"),
    ("highlighted",  "fg:#00d7ff bold"),
    ("selected",     "fg:#00ff87 bold"),
    ("separator",    "fg:#444444"),
    ("instruction",  "fg:#888888"),
    ("answer",       "fg:#00ff87 bold"),
])


def load_questions() -> list:
    if not os.path.exists(QUESTIONS_PATH):
        console.print(f"[red]오류:[/red] {QUESTIONS_PATH} 파일이 없습니다.")
        console.print("먼저 [bold]python parse_pdf.py[/bold] 를 실행하세요.")
        sys.exit(1)
    with open(QUESTIONS_PATH, encoding="utf-8") as f:
        return json.load(f)


def load_wrong_log() -> list:
    if not os.path.exists(WRONG_LOG_PATH):
        return []
    with open(WRONG_LOG_PATH, encoding="utf-8") as f:
        return json.load(f)


def save_wrong_log(wrong_numbers: list) -> None:
    with open(WRONG_LOG_PATH, "w", encoding="utf-8") as f:
        json.dump(sorted(wrong_numbers), f, ensure_ascii=False)


def render_question(q: dict, idx: int, total: int) -> None:
    """문제 본문과 보기를 패널로 출력."""
    # 헤더: 문제 번호 + 진행 상황
    multi_tag = "  [yellow bold](2개 선택)[/yellow bold]" if q["multiple"] else ""
    title = f"[bold cyan]Q{q['number']}[/bold cyan]  [dim]{idx} / {total}[/dim]{multi_tag}"

    # 문제 본문
    question_text = Text(q["question"], style="white")

    console.print()
    console.print(Panel(question_text, title=title, border_style="cyan", padding=(1, 2)))

    # 보기 테이블
    table = Table(box=box.ROUNDED, show_header=False, border_style="dim white",
                  padding=(0, 1), expand=False)
    table.add_column("key",  style="bold yellow",  width=3, no_wrap=True)
    table.add_column("text", style="white")

    for letter, text in sorted(q["choices"].items()):
        table.add_row(letter, text)

    console.print(table)
    console.print()


def ask_question(q: dict, idx: int, total: int) -> bool | None:
    """문제 출제 후 정답 여부 반환. 종료 요청이면 None 반환."""
    render_question(q, idx, total)

    choices = [f"{k}. {v}" for k, v in sorted(q["choices"].items())]
    quit_choice = "― 종료 (q)"

    try:
        if q["multiple"]:
            expected = len(q["answers"])
            selected = questionary.checkbox(
                f"{expected}개를 선택하세요  (스페이스=선택, 엔터=확인)",
                choices=choices + [quit_choice],
                style=QUIZ_STYLE,
            ).ask()
        else:
            selected = questionary.select(
                "정답을 선택하세요  (↑↓ 이동, 엔터=확인)",
                choices=choices + [quit_choice],
                style=QUIZ_STYLE,
            ).ask()
            selected = [selected] if selected else []

    except (KeyboardInterrupt, EOFError):
        return None

    # 취소(Ctrl-C) 또는 종료 선택
    if selected is None or quit_choice in selected:
        return None

    # 선택지에서 알파벳만 추출 (예: "A. 보기텍스트" → "A")
    user_answers = sorted(set(s[0] for s in selected if re.match(r'^[A-E]', s)))

    if q["multiple"] and len(user_answers) != len(q["answers"]):
        console.print(f"[red]{len(q['answers'])}개를 선택해야 합니다.[/red]")
        return ask_question(q, idx, total)

    correct = user_answers == q["answers"]

    if correct:
        console.print(
            Panel(f"[bold green]✓  정답입니다![/bold green]  →  [bold]{', '.join(q['answers'])}[/bold]",
                  border_style="green", padding=(0, 2))
        )
    else:
        # 오답 시: 정답 보기를 녹색으로 강조한 테이블 다시 출력
        answer_set = set(q["answers"])
        result_table = Table(box=box.ROUNDED, show_header=False,
                             border_style="red", padding=(0, 1))
        result_table.add_column("key", width=3, no_wrap=True)
        result_table.add_column("text")

        for letter, text in sorted(q["choices"].items()):
            if letter in answer_set:
                result_table.add_row(
                    f"[bold green]{letter}[/bold green]",
                    f"[bold green]{text}[/bold green]",
                )
            elif letter in user_answers:
                result_table.add_row(
                    f"[bold red]{letter}[/bold red]",
                    f"[dim red]{text}[/dim red]",
                )
            else:
                result_table.add_row(f"[dim]{letter}[/dim]", f"[dim]{text}[/dim]")

        console.print(
            Panel(f"[bold red]✗  오답입니다.[/bold red]   내 선택: [dim]{', '.join(user_answers)}[/dim]",
                  border_style="red", padding=(0, 2))
        )
        console.print(result_table)

    # 해설 출력
    explanation = q.get("explanation", "").strip()
    if explanation:
        console.print(
            Panel(Text(explanation, style="white"),
                  title="[bold yellow]해설[/bold yellow]",
                  border_style="yellow", padding=(1, 2))
        )
    else:
        console.print("[dim]해설이 제공되지 않은 문제입니다.[/dim]")

    return correct


def print_result(correct: int, total: int, wrong_numbers: list) -> None:
    pct = correct / total * 100 if total else 0
    color = "green" if pct >= 70 else "yellow" if pct >= 50 else "red"

    table = Table(title="최종 결과", box=box.DOUBLE_EDGE, border_style="cyan",
                  show_header=False, padding=(0, 2))
    table.add_column(style="dim", width=14)
    table.add_column(style="bold", justify="right")

    table.add_row("푼 문제", str(total))
    table.add_row("정답", f"[green]{correct}[/green]")
    table.add_row("오답", f"[red]{total - correct}[/red]")
    table.add_row("정답률", f"[{color}]{pct:.1f}%[/{color}]")

    console.print()
    console.print(table)

    if wrong_numbers:
        console.print(f"\n[dim]틀린 문제: {', '.join(str(n) for n in sorted(wrong_numbers))}[/dim]")
        save_wrong_log(wrong_numbers)
        console.print("[dim]wrong_answers.json 저장 완료 → --retry 로 재도전[/dim]")
    else:
        console.print("\n[bold green]모두 맞혔습니다! 🎉[/bold green]")
    console.print()


def main() -> None:
    parser = argparse.ArgumentParser(description="AWS SAA-C03 터미널 퀴즈")
    parser.add_argument("--random", action="store_true", help="랜덤 순서로 출제")
    parser.add_argument("--start",  type=int, metavar="N",            help="N번 문제부터 시작")
    parser.add_argument("--range",  type=int, nargs=2, metavar=("FROM", "TO"), help="범위 지정")
    parser.add_argument("--retry",  action="store_true",              help="틀린 문제만 재도전")
    parser.add_argument("--count",  type=int, metavar="N",            help="최대 N문제")
    args = parser.parse_args()

    all_questions = load_questions()
    questions = all_questions

    if args.retry:
        wrong_nums = set(load_wrong_log())
        if not wrong_nums:
            console.print("[yellow]저장된 오답이 없습니다.[/yellow]")
            sys.exit(0)
        questions = [q for q in questions if q["number"] in wrong_nums]
        console.print(f"[cyan]오답 재도전 모드:[/cyan] {len(questions)}문제")

    elif args.range:
        from_n, to_n = args.range
        questions = [q for q in questions if from_n <= q["number"] <= to_n]
        console.print(f"[cyan]범위 모드:[/cyan] Q{from_n}~Q{to_n}  ({len(questions)}문제)")

    elif args.start:
        questions = [q for q in questions if q["number"] >= args.start]
        console.print(f"[cyan]Q{args.start}번부터 시작[/cyan]  ({len(questions)}문제)")

    if args.random:
        random.shuffle(questions)

    if args.count:
        questions = questions[: args.count]

    if not questions:
        console.print("[red]출제할 문제가 없습니다.[/red]")
        sys.exit(0)

    total = len(questions)
    console.print(Rule(f"[bold cyan]AWS SAA-C03 퀴즈[/bold cyan]  총 {total}문제"))

    correct_count = 0
    wrong_numbers = []

    for idx, q in enumerate(questions, 1):
        result = ask_question(q, idx, total)
        if result is None:
            console.print("\n[dim]퀴즈를 종료합니다.[/dim]")
            answered = idx - 1
            if answered > 0:
                print_result(correct_count, answered, wrong_numbers)
            return
        if result:
            correct_count += 1
        else:
            wrong_numbers.append(q["number"])

    print_result(correct_count, total, wrong_numbers)


if __name__ == "__main__":
    main()

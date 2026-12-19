"""오픈모델 스타터 키트: python kit.py init|update <폴더>, python kit.py doctor, python kit.py eval run"""
import argparse
import sys
from pathlib import Path


def ask(question):
    try:
        return input(f"{question} [y/N] ").strip().lower() in ("y", "yes", "예", "네")
    except EOFError:
        print()
        return False


def main(argv):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    from kitlib import project

    parser = argparse.ArgumentParser(prog="kit.py", description="오픈모델 스타터 키트")
    commands = parser.add_subparsers(dest="command", required=True)
    p = commands.add_parser("init", help="프로젝트에 규칙, 스킬, 검사, 커밋 관문을 설치")
    p.add_argument("folder", type=Path)
    p.add_argument("--yes", action="store_true", help="모든 질문에 예로 답함")
    p.add_argument("--kind", choices=project.KINDS,
                   help="code: 코딩용(기본), work: 기획·마케팅 업무용. 이미 설치된 폴더에서는 설치된 종류를 따름")
    p = commands.add_parser("update", help="키트의 새 내용을 설치된 프로젝트에 반영")
    p.add_argument("folder", type=Path)
    p = commands.add_parser("doctor", help="모델 서버의 응답, 도구 호출, 속도를 점검")
    p.add_argument("--models", type=Path, help="모델 목록 파일 (기본: 홈 폴더의 .open-model-kit/models.toml)")
    p = commands.add_parser("eval", help="같은 과제를 조건별로 돌려 통과율을 비교")
    actions = p.add_subparsers(dest="action", required=True)
    p = actions.add_parser("run", help="평가를 실행. 끊긴 뒤 다시 실행하면 남은 것만 돌림")
    p.add_argument("--config", type=Path, required=True, help="평가 설정 파일 (예시: evals/eval.example.toml)")
    p.add_argument("--pilot", action="store_true", help="유형이 서로 다른 과제 셋만 한 번씩")
    p.add_argument("--only", help="돌릴 과제 id. 여럿이면 쉼표로 나눔")
    p = actions.add_parser("report", help="지금까지의 결과로 보고서(report.md)를 만듦")
    p.add_argument("--config", type=Path, required=True, help="평가를 돌릴 때 쓴 설정 파일")
    p = actions.add_parser("work-init", help="업무용 템플릿을 잴 폴더를 만듦 (자료만 있는 폴더와 키트를 설치한 폴더)")
    p.add_argument("folder", type=Path)
    p = actions.add_parser("work-score", help="그 폴더에 저장한 답을 세어 보고서(report.md)를 만듦")
    p.add_argument("folder", type=Path)
    args = parser.parse_args(argv)
    if args.command == "eval" and args.action in ("work-init", "work-score"):
        from kitlib import work_eval
        try:
            return (work_eval.init_trial if args.action == "work-init" else work_eval.score)(args.folder.resolve())
        except ValueError as e:
            print(e)
            return 2
    if args.command == "eval":
        from kitlib import evals
        try:
            config = evals.load_config(args.config.resolve())
            if args.action == "report":
                from kitlib import eval_report
                print(f"보고서를 썼습니다: {eval_report.write_report(config)}")
                return 0
            return evals.run_all(config, args.pilot, args.only.split(",") if args.only else None)
        except ValueError as e:
            print(e)
            return 2
    if args.command == "doctor":
        from kitlib import doctor
        return doctor.run_doctor(args.models or doctor.DEFAULT_MODELS)
    try:
        if args.command == "update":
            return project.update(args.folder.resolve())
        return project.init(args.folder.resolve(), (lambda q: True) if args.yes else ask, args.kind)
    except project.ManifestError as e:
        print(e)
        return 1


if __name__ == "__main__":
    try:
        import tomllib  # noqa: F401  (3.11에서 추가된 모듈)
    except ImportError:
        sys.stderr.reconfigure(encoding="utf-8")
        sys.exit(f"Python 3.11 이상이 필요합니다. 지금 버전: {sys.version.split()[0]}")
    sys.exit(main(sys.argv[1:]))

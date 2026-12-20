# 사용자 가이드

키트를 받아 설치하고, 에이전트에게 일을 시키고, 커밋이 막혔을 때 푸는 방법까지 차례로 설명합니다. 예시는 Windows PowerShell 기준입니다.

- [1. 준비](#1-준비)
- [2. 키트 받기](#2-키트-받기)
- [3. 프로젝트에 설치하기](#3-프로젝트에-설치하기)
- [4. 검사 명령 채우기](#4-검사-명령-채우기)
- [5. 에이전트에게 일 시키기](#5-에이전트에게-일-시키기)
- [6. 커밋이 막혔을 때](#6-커밋이-막혔을-때)
- [7. 모델 서버 점검하기](#7-모델-서버-점검하기)
- [8. 팀에서 함께 쓰기](#8-팀에서-함께-쓰기)
- [9. 갱신하기와 지우기](#9-갱신하기와-지우기)
- [10. 한글이 깨질 때](#10-한글이-깨질-때)
- [11. 한계](#11-한계)
- [12. 기획·마케팅 업무에 쓰기](#12-기획마케팅-업무에-쓰기)

## 1. 준비

Python 3.11 이상과 git이 있어야 합니다.

```powershell
python --version
```

```powershell
git --version
```

`python`을 쳤을 때 스토어가 열리거나 아무것도 나오지 않으면 `py --version`을 해 보세요. `py`가 된다면 이 가이드의 `python`을 모두 `py`로 바꿔 쓰면 됩니다.

## 2. 키트 받기

PC마다 한 번만 합니다. 예시는 `C:\open-model-kit`에 둡니다. 다른 곳에 두었다면 경로를 바꿔 쓰세요.

```powershell
git clone https://github.com/demonicksj/open-model-kit.git C:\open-model-kit
```

`git clone`이 막힌 PC라면 GitHub에서 **Code → Download ZIP**으로 받아 압축을 풉니다. 푼 폴더를 `C:\open-model-kit`으로 옮겨, 그 안에 `kit.py`가 바로 보이게 둡니다.

## 3. 프로젝트에 설치하기

내 프로젝트 폴더로 이동해서 실행합니다. git 저장소가 아니면 먼저 `git init`을 합니다.

```powershell
python C:\open-model-kit\kit.py init .
```

두 가지를 묻습니다. 그냥 Enter를 누르면 "아니오"이니 `y`를 입력하세요.

```
  설치함     AGENTS.md
  설치함     harness/check.py
찾은 검사 명령
  quick: ['{python} -m unittest discover -s tests']
  full: ['{python} -m unittest discover -s tests']
이 명령을 harness/check.toml에 적을까요? [y/N] y
  설치함     harness/check.toml
커밋할 때 전체 검사를 돌리는 git 훅을 설치할까요? [y/N] y
커밋 관문을 설치했습니다. 커밋할 때마다 전체 검사를 돌립니다.
```

| 이런 말이 나오면 | 할 일 |
|---|---|
| 검사 명령을 찾지 못했습니다 | [4장](#4-검사-명령-채우기)을 보고 직접 채웁니다. 비어 있으면 커밋 관문은 아무것도 검사하지 않습니다 |
| 그대로 둠 AGENTS.md | 이미 쓰던 파일이라 바꾸지 않았습니다. 키트의 `template/AGENTS.md`에서 필요한 내용을 직접 합칩니다 |
| 이미 쓰는 git 훅이 있어 손대지 않았습니다 | 화면에 나온 내용을 안내된 훅 파일의 첫 줄(`#!/bin/sh`) 바로 다음에 넣습니다 |

전체 검사를 한 번 돌려 봅니다.

```powershell
python harness/check.py full
```

```
  0.5초  {python} -m unittest discover -s tests
통과 (합계 0.5초)
```

통과하면 설치된 파일을 커밋합니다.

```powershell
git add AGENTS.md .agents harness
```

```powershell
git commit -m "오픈모델 키트 설치"
```

## 4. 검사 명령 채우기

`harness/check.toml`에 이 프로젝트의 테스트와 린트 명령을 적습니다. **에이전트에게 일을 시키기 전에 사람이 채우고 커밋하세요.** 이 파일이 "완료"의 기준이 됩니다.

```toml
quick = ["{python} -m ruff check ."]
full = ["{python} -m ruff check .", "{python} -m pytest -q"]
timeout_seconds = 240
protected = ["harness/"]
```

| 항목 | 뜻 |
|---|---|
| `quick` | 고칠 때마다 돌리는 검사. 1~2초 안에 끝나는 것만 둡니다 |
| `full` | 끝내기 전과 커밋할 때 돌리는 전체 검사. 앞에서부터 돌리다 처음 실패한 곳에서 멈춥니다 |
| `timeout_seconds` | 한 번 돌릴 때 모든 명령을 합친 제한 시간(초) |
| `protected` | 에이전트가 바꾸면 안 되는 경로. `/`로 끝나면 폴더 전체입니다 |
| `{python}` | 지금 도는 Python으로 바뀝니다. 프로젝트에 `.venv`가 있으면 그 Python을 씁니다 |

Python과 Node용 예시는 키트의 `examples/` 폴더에 있습니다.

이미 커밋한 뒤에 고쳤다면 [6장의 "검사 설정을 사람이 바꾼 경우"](#검사-설정을-사람이-바꾼-경우)대로 커밋합니다.

## 5. 에이전트에게 일 시키기

### 도구 연결

| 도구 | 할 일 |
|---|---|
| OpenCode | 따로 할 일이 없습니다 |
| 그 밖의 도구 | `AGENTS.md`를 읽는 도구인지 확인합니다 |

규칙을 읽었는지 확인하려면 새 대화에서 이렇게 물어보세요.

> 이 프로젝트의 작업 규칙에서 완료의 기준이 뭐야?

`check.py quick`과 `full`을 답하면 잘 읽은 것입니다. 답하지 못하면 `AGENTS.md`를 읽으라고 직접 말해 주세요.

### 규칙과 스킬의 언어

`AGENTS.md`와 스킬은 영어로 적혀 있습니다. 첫 줄에 사용자에게는 한국어로 답하라고 적어 두었으므로, 요청과 답은 한국어로 주고받습니다. 검사 스크립트가 내는 안내문도 한국어입니다.

한국어로 쓴 규칙과 스킬은 키트의 `evals/kits/ko/`에 있습니다. 내용은 영어판과 같습니다. 팀이 규칙을 한국어로 읽고 고치려면 그 폴더의 `AGENTS.md`와 `.agents/skills`를 프로젝트에 복사하고, `AGENTS.md`의 `{{CHECK}}` 두 곳을 영어판에 적혀 있던 검사 명령(예: `python harness/check.py`)으로 바꿉니다. 이렇게 바꾼 파일은 직접 고친 파일이 되므로, 이후 `update`는 덮어쓰지 않고 차이만 보여 줍니다.

영어 규칙이 한국어 규칙보다 결과가 나은지는 아직 재 보지 않았습니다. 재는 방법은 [평가 가이드](eval-guide.md)에 있습니다.

### 모델 고르기

| 할 일 | 추천 모델 | 추론 강도 |
|---|---|---|
| 계획, 구현, 디버깅 | DeepSeek V4.1 Flash 1214 | 중간 |
| 범위가 정해진 독립 작업 | Qwen3.8-Flash-Next (대안: 27B) | 낮음 |
| 리뷰 | 코드를 쓰지 않은 쪽 모델 | 높음 |
| 대화 압축, 제목 | Gemma 4 26B A4B | 끔 |

기본은 DeepSeek 하나로 합니다. 서로 독립된 작업이 둘 이상일 때만 Qwen에 나눠 주세요. 이 배치는 공개 자료를 보고 정한 추천이고, 회사 환경에서 성능을 재 본 결과는 아닙니다.

Qwen3.8-Flash-Next는 자체 라이선스이니 회사에서 써도 되는지 먼저 확인하세요. 안 되면 Apache 2.0인 27B를 씁니다.

### 요청하는 법

원하는 동작과 확인할 수 있는 결과를 함께 적으면 잘 됩니다.

> 주문 목록을 CSV로 내려받게 해 줘. 엑셀에서 열었을 때 한글이 깨지지 않아야 하고, 화면에 건 검색 조건이 파일에도 적용돼야 해.

에이전트는 상황에 맞는 스킬을 골라 씁니다. 직접 시킬 수도 있습니다.

| 상황 | 스킬 | 이렇게 말하기 |
|---|---|---|
| 큰 작업이거나 요구가 모호함 | `plan-work` | "plan-work 스킬로 계획부터 세워 줘" |
| 기능을 만듦 | `build-step` | "build-step 스킬로 하나씩 만들어 줘" |
| 테스트가 실패함 | `fix-failure` | "fix-failure 스킬로 원인부터 찾아 줘" |
| 변경을 검토함 | `review-change` | 새 대화나 다른 모델에서 "review-change 스킬로 이 변경을 검토해 줘" |
| 파일을 많이 읽거나 단계가 많음 | `keep-notes` | "keep-notes 스킬로 메모하면서 진행해 줘" |
| 다른 에이전트에게 일을 맡김 | `hand-off` | "hand-off 스킬 형식으로 결과를 돌려줘" |

`keep-notes`를 쓰면 메모가 `.agents/notes/` 폴더에 생깁니다. 이 폴더의 파일은 커밋되지 않습니다. 작업이 어디까지 갔는지 궁금하면 이 메모를 열어 보세요. 비밀번호, 키, 내부 주소는 메모에 적지 않게 되어 있지만, 다른 사람에게 보내기 전에는 직접 확인하세요.

에이전트가 "완료했다"고 하면 `python harness/check.py full`의 결과를 함께 보여 달라고 하세요.

규칙에는 요청하지 않은 되돌릴 수 없는 명령(파일 삭제, `git reset --hard`, 강제 푸시) 앞에서 멈추라고 적혀 있습니다. 다만 규칙은 모델이 어길 수 있습니다. 도구에 명령 승인 설정이 있으면 삭제와 강제 푸시는 승인을 받게 두세요.

## 6. 커밋이 막혔을 때

화면에 이유와 다음에 할 일이 나옵니다.

| 화면에 나온 말 | 뜻 | 할 일 |
|---|---|---|
| 실패한 명령 | 테스트나 린트가 실패함 | 오류를 고치고 `git add` 뒤 다시 커밋합니다. 에이전트에게는 "fix-failure 스킬로 고쳐 줘"라고 합니다 |
| 시간 초과 | 검사가 제한 시간을 넘김 | 멈춘 테스트가 있는지 봅니다. 원래 오래 걸리면 `timeout_seconds`를 늘립니다 |
| 커밋할 내용과 작업 폴더의 내용이 다릅니다 | `git add`를 한 뒤에 파일을 또 고침 | `git add`를 다시 하고 커밋합니다 |
| 보호된 파일이 바뀌었습니다 | `harness/` 파일이 바뀜 | 에이전트가 바꿨으면 되돌립니다. 내가 바꿨으면 아래를 봅니다 |
| 검사 스크립트가 바뀌어 커밋을 막았습니다 | `harness/check.py`가 바뀜 | 위와 같습니다. `kit.py update` 뒤라면 정상이니 아래처럼 커밋합니다 |
| harness/check.py가 없어 커밋을 막았습니다 | 검사 스크립트가 지워짐 | `git checkout HEAD -- harness/check.py`로 되살립니다 |
| 검사 설정 오류 | `check.toml`의 문법이 틀림 | 따옴표와 대괄호를 확인합니다 |
| 설정 필요 | 검사 명령이 비어 있음 | 커밋은 되지만 검사하지 않은 것입니다. [4장](#4-검사-명령-채우기)대로 채웁니다 |
| 경고: 테스트 파일이 지워졌습니다, 건너뛰는 테스트가 늘었습니다 | 테스트가 약해졌을 수 있음 | 커밋은 됩니다. 일부러 한 것인지 확인합니다 |

"실패한 명령"에 나온 줄을 PowerShell에서 직접 돌려 볼 때, 줄이 따옴표로 시작하면 맨 앞에 `&`와 빈칸을 붙입니다.

### 검사 설정을 사람이 바꾼 경우

에이전트가 검사를 느슨하게 만들지 못하도록 `harness/` 변경은 기본으로 막습니다. 사람이 일부러 바꿨을 때만 아래처럼 커밋합니다.

```powershell
$env:KIT_ALLOW_PROTECTED = "1"; git commit -am "검사 설정 변경"; Remove-Item Env:KIT_ALLOW_PROTECTED
```

Git Bash에서는 이렇게 합니다.

```sh
KIT_ALLOW_PROTECTED=1 git commit -am "검사 설정 변경"
```

이 환경 변수를 PC에 늘 켜 두면 보호가 꺼집니다. 에이전트에게 쓰라고 하지도 마세요.

## 7. 모델 서버 점검하기

모델이 똑똑해도 서버 설정이 맞지 않으면 도구를 부르지 못하거나 느립니다. 처음 연결할 때와 서버가 바뀌었을 때 점검하세요.

1. 예시 파일을 홈 폴더로 복사합니다.

   ```powershell
   New-Item -ItemType Directory -Force "$HOME\.open-model-kit"
   ```

   ```powershell
   Copy-Item C:\open-model-kit\examples\models.example.toml "$HOME\.open-model-kit\models.toml"
   ```

2. `models.toml`을 열어 `base_url`과 `model`을 회사 서버에 맞게 고칩니다. 키가 필요 없는 서버면 `api_key_env` 줄을 지웁니다.

3. 키는 파일에 적지 않습니다. Windows 검색에서 "계정의 환경 변수 편집"을 열어 `OPEN_MODEL_API_KEY`라는 이름으로 추가하고, PowerShell을 새로 엽니다.

4. 점검합니다.

   ```powershell
   python C:\open-model-kit\kit.py doctor
   ```

아래는 시험용 서버에서 나온 결과입니다.

```
DeepSeek (메인) (deepseek-model-name)
  PASS  응답: 정상
  PASS  도구 호출: 정상
  WARN  동시 도구 호출: 한 번에 하나만 부릅니다. 파일을 여러 개 읽을 때 느려질 수 있습니다.
  PASS  도구 호출 강제: 정상
  WARN  JSON 형식 강제: 답이 스키마에 맞지 않습니다. 구조화된 답을 요구하는 기능은 결과를 다시 확인해야 합니다.
  PASS  추론 강도: 출력 토큰 low 7, high 7. 값이 실제로 반영되는지는 이 숫자로 판단하세요.
  PASS  첫 응답과 캐시: 첫 글자까지 1.20초, 같은 요청을 다시 보내면 0.20초
```

| 결과 | 할 일 |
|---|---|
| 응답 FAIL | 주소, 키, 프록시(`NO_PROXY`), 회사 인증서를 확인합니다 |
| 도구 호출 FAIL | 이대로는 에이전트로 쓸 수 없습니다. 서버 담당자에게 도구 호출 파서 설정을 요청합니다 |
| 동시 도구 호출 WARN | 쓸 수 있지만 파일을 여러 개 읽을 때 느립니다 |
| 도구 호출 강제 WARN | 쓸 수 있습니다. 다만 모델이 도구를 쓰지 않고 글로만 답하고 끝낼 수 있으니, 에이전트가 "완료했다"고 하면 검사 결과를 꼭 확인합니다 |
| JSON 형식 강제 WARN | 코딩 작업에는 영향이 없습니다. 정해진 형식의 답을 받아 쓰는 기능을 만들 때는 받은 답을 다시 검사해야 합니다 |
| 추론 강도 WARN | 값을 받지 않는 서버면 기본값으로 씁니다. "확인하지 못했습니다"라고 나오면 다시 점검합니다 |
| 추론 강도 PASS인데 토큰 수가 비슷함 | 서버가 값을 받기만 하고 반영하지 않는 것일 수 있습니다 |
| 첫 응답과 캐시 WARN | 대화가 길어질수록 느려집니다. 서버 담당자에게 프롬프트 캐시 설정을 문의합니다 |

결과를 다른 사람에게 보낼 때는 회사 주소가 들어 있지 않은지 확인하세요.

## 8. 팀에서 함께 쓰기

규칙, 스킬, 검사 설정은 저장소에 커밋되어 팀원에게 그대로 전달됩니다. **커밋 관문은 전달되지 않습니다.** git 훅은 PC마다 따로 있기 때문입니다.

팀원은 저장소를 받은 뒤 [2장](#2-키트-받기)과 [3장](#3-프로젝트에-설치하기)의 `init`을 한 번 실행합니다. 이미 커밋된 설정은 바뀌지 않습니다.

CI에도 아래 검사를 넣으세요. 종료 코드가 0이 아니면 실패로 처리합니다. 검사 명령이 비어 있을 때 나오는 2도 실패입니다.

```sh
python harness/check.py full
```

CI에는 커밋 전 변경이 없어서 `harness/` 변경과 약해진 테스트를 잡지 못합니다. 리뷰할 때 `harness/`가 바뀐 변경은 사람이 확인하세요.

## 9. 갱신하기와 지우기

### 갱신하기

키트를 새로 받은 뒤 프로젝트에 반영합니다.

```powershell
git -C C:\open-model-kit pull
```

```powershell
python C:\open-model-kit\kit.py update .
```

직접 고친 파일은 바꾸지 않고 차이만 보여 줍니다. 지운 파일은 다시 만들지 않습니다. `harness/` 파일이 바뀌었다는 말이 나오면 내용을 확인하고 [이 방법](#검사-설정을-사람이-바꾼-경우)으로 커밋합니다. "추가함"이라고 나온 파일이 있으면 먼저 `git add`를 합니다.

0.1.0을 설치한 프로젝트를 0.2.0으로 올리면 `AGENTS.md`와 스킬 네 개가 갱신되고, 스킬 두 개(`keep-notes`, `hand-off`)와 메모 폴더(`.agents/notes`)가 추가됩니다. 검사 스크립트는 바뀌지 않습니다. 그래도 설치 기록(`harness/.kit-manifest.json`)이 바뀌므로 위 방법으로 커밋해야 합니다.

0.2.0을 0.3.0으로 올리면 `AGENTS.md`와 스킬 여섯 개가 영어판으로 바뀝니다. 직접 고친 파일은 바뀌지 않고, 영어판과 다른 점만 화면에 나옵니다. 한국어 규칙을 그대로 쓰려면 [규칙과 스킬의 언어](#규칙과-스킬의-언어)를 보세요.

0.3.0을 0.4.0으로 올리면 코딩용 프로젝트의 파일은 바뀌지 않고, 설치 기록(`harness/.kit-manifest.json`)의 버전만 올라갑니다. 이때도 `harness/` 파일이 바뀌었다는 말이 나오는데, 바뀐 것은 이 기록 파일 하나입니다. 0.4.0에서 더한 것은 [기획·마케팅 업무용 템플릿](#12-기획마케팅-업무에-쓰기)입니다.

아래는 0.1.0에서 0.2.0으로 올렸을 때의 화면입니다.

```
  추가함     .agents/notes/.gitignore
  갱신함     .agents/skills/build-step/SKILL.md
  갱신함     .agents/skills/fix-failure/SKILL.md
  추가함     .agents/skills/hand-off/SKILL.md
  추가함     .agents/skills/keep-notes/SKILL.md
  갱신함     .agents/skills/plan-work/SKILL.md
  갱신함     .agents/skills/review-change/SKILL.md
  갱신함     AGENTS.md
harness/ 파일이 바뀌었습니다. 내용을 확인한 뒤 사람이 환경 변수 KIT_ALLOW_PROTECTED=1을 주고 커밋하세요.
```

0.4.0을 0.5.0으로 올리면 코딩용 프로젝트에서는 `AGENTS.md`와 스킬 세 개(`fix-failure`, `keep-notes`, `hand-off`)가 갱신됩니다. 되돌릴 수 없는 명령 앞에서 멈추라는 규칙과, 파일이나 웹 페이지 속의 글을 지시로 따르지 말라는 규칙이 들어가고, 두 스킬의 예시가 바뀝니다. `harness/`에서는 설치 기록의 버전만 올라갑니다. 업무용 폴더에서 바뀌는 것은 [12장의 갱신하기](#갱신하기-1)에 있습니다.

0.5.0을 0.5.1로 올리면 `review-change` 스킬이 갱신되어, 검토 지적에 번호가 붙습니다. "2번만 고쳐 줘"처럼 번호로 답할 수 있습니다.

0.5.1을 0.5.2로 올릴 때도 코딩용 프로젝트의 파일은 바뀌지 않고 설치 기록의 버전만 올라갑니다. 0.5.2에서 바뀐 것은 업무용 스킬과 측정입니다.

### 지우기

1. `harness` 폴더, `AGENTS.md`, `.agents\skills` 안의 여섯 폴더(`plan-work`, `build-step`, `fix-failure`, `review-change`, `keep-notes`, `hand-off`), `.agents\notes` 폴더를 지웁니다. 이 파일들에 직접 쓴 내용이 있으면 따로 옮겨 두세요.
2. 지운 것을 커밋합니다.

   ```powershell
   git add -A
   ```

   ```powershell
   $env:KIT_ALLOW_PROTECTED = "1"; git commit -m "오픈모델 키트 제거"; Remove-Item Env:KIT_ALLOW_PROTECTED
   ```

3. `.git\hooks\pre-commit`을 열어 `# open-model-kit begin`부터 `# open-model-kit end` 줄까지 지웁니다. 지우지 않아도 커밋은 되지만 "검사하지 않았습니다"라는 말이 계속 나옵니다.

## 10. 한글이 깨질 때

### PowerShell에서 한글이 깨질 때

화면에 바로 나올 때는 괜찮지만, `... | Select-String`이나 `$o = ...`처럼 PowerShell이 출력을 받으면 깨질 수 있습니다. 아래를 먼저 실행하세요.

```powershell
[Console]::OutputEncoding = [Text.Encoding]::UTF8
```

에이전트가 PowerShell로 명령을 실행한다면 이 줄을 PowerShell 프로필에 넣습니다. 그래야 에이전트가 실패 이유를 읽을 수 있습니다.

## 11. 한계

- 커밋 관문은 `git commit --no-verify`로 건너뛸 수 있습니다. 확실히 막으려면 CI가 필요합니다.
- `git merge`, `rebase`, `cherry-pick`처럼 git이 `pre-commit` 훅을 부르지 않는 경우에는 검사가 돌지 않습니다.
- 검사는 작업 폴더에서 돕니다. `git add`를 빠뜨린 새 파일은 잡지 못합니다.
- 보호된 파일과 약해진 테스트는 `quick`이 아니라 `full`과 커밋에서만 봅니다.
- 테스트 파일을 지우거나 건너뛰게 한 것은 경고만 합니다. 파일 안의 테스트 함수를 지운 것은 찾지 못합니다.
- 제한 시간을 넘긴 명령은 자식 프로그램까지 끝냅니다. 다만 Git Bash 스크립트가 다른 스크립트를 부른 경우에는 남는 프로그램이 있을 수 있습니다.
- Linux에서는 아직 확인하지 않았습니다.

키트가 회사 모델에서 실제로 효과가 있는지 재려면 [평가 가이드](eval-guide.md)를 보세요.

## 12. 기획·마케팅 업무에 쓰기

보고서 문구, 경쟁사 질문, Feature 정의, user story, HTML 페이지 같은 일을 채팅 도구에서 시킬 때 쓰는 템플릿입니다. 채팅 도구가 업무 폴더를 바라보게 해 두고 씁니다. 코딩용과 달리 검사 스크립트와 커밋 관문이 없고, git 저장소가 아닌 폴더에도 설치됩니다.

Python 3.11 이상이 필요합니다. 키트를 받는 방법은 [1. 준비](#1-준비)와 [2. 키트 받기](#2-키트-받기)에 있습니다. git은 키트를 받을 때만 쓰고, 업무 폴더에는 없어도 됩니다. `python`이 실행되지 않는 PC에서는 `py`로 바꿔 씁니다.

### 설치하기

업무 폴더로 이동해 설치합니다. 묻는 것은 없습니다.

```powershell
python C:\open-model-kit\kit.py init . --kind work
```

```
  설치함     .agents/skills/build-html-page/SKILL.md
  설치함     .agents/skills/competitor-brief/SKILL.md
  설치함     .agents/skills/define-feature/SKILL.md
  설치함     .agents/skills/review-draft/SKILL.md
  설치함     .agents/skills/write-report-lines/SKILL.md
  설치함     .agents/skills/write-user-stories/SKILL.md
  설치함     AGENTS.md
  설치함     examples/competitor-brief.md
  설치함     examples/feature-definition.md
  설치함     examples/page.html
  설치함     examples/README.md
  설치함     examples/report-lines.md
  설치함     examples/user-stories.md
  설치함     outputs/README.md
  설치함     sources/README.md
  설치함     tools/check_html.py
업무용 템플릿을 설치했습니다. 채팅 도구의 시스템 프롬프트에 넣을 문구는 C:\open-model-kit\examples\work-system-prompt.txt에 있습니다.
```

한 폴더에는 한 종류만 설치합니다. 코딩용 키트가 있는 폴더에는 업무용을 설치할 수 없고, 그 반대도 같습니다.

### 시스템 프롬프트 넣기

채팅 도구가 `AGENTS.md`를 스스로 읽지 않을 수 있습니다. 채팅 도구의 시스템 프롬프트(맞춤 지시) 칸에 아래 문구를 넣어 두세요. 키트의 `examples/work-system-prompt.txt`에 같은 내용이 있습니다.

```
Before you answer, read AGENTS.md in the project folder and follow it.
When a situation in its skill table applies, open that skill file and follow its steps.
Reply to the user in Korean.
```

읽었는지 확인하려면 새 대화에서 "이 폴더의 작업 규칙에서 근거를 찾지 못한 수치는 어떻게 쓰라고 돼 있어?"라고 물어보세요. `[확인 필요]`로 표시한다고 답하면 잘 읽은 것입니다.

### 자료 넣기

`sources/` 폴더에 경쟁사 자료, 시장 보고서, 회사 문서를 넣습니다. 모델은 이 폴더를 가장 먼저 보고, 모자란 것만 웹에서 찾습니다. 파일 이름에 무엇에 대한 자료인지와 날짜를 넣어 두세요.

자료가 없으면 모델이 쓸 수 있는 사실도 없습니다. 경쟁사 질문에 "자료 없음"이나 `[확인 필요]`가 많이 나오면 자료를 더 넣어야 한다는 뜻입니다.

### 예시 바꾸기

`examples/` 폴더의 예시는 지어낸 제품으로 쓴 것입니다. 팀의 실제 좋은 결과물로 바꿔 넣으면 형식과 문체가 훨씬 잘 맞습니다.

- 파일 이름은 그대로 두고 내용만 바꿉니다.
- 답에 섞여 나와도 괜찮은 내용만 넣으세요. 모델이 예시의 수치나 이름을 답에 옮겨 쓸 수 있습니다.
- `examples/page.html`은 글꼴, 색, 여백의 기준이 되는 견본 페이지입니다. 팀이 쓰는 모양으로 바꿔 두면 만드는 페이지가 그 모양을 따릅니다. 글꼴과 색은 `<style>` 블록 안에 두세요. 모델은 그 블록을 그대로 복사해 씁니다.
- 이 폴더의 파일은 `kit.py update`를 해도 바뀌지 않습니다.

### 요청하는 법

스킬 이름을 말하지 않아도 되지만, 말해 주면 더 확실히 따릅니다.

| 하려는 일 | 이렇게 말하면 | 따르는 스킬 |
|---|---|---|
| 보고서 문구 쓰기, 줄이기 | "이 내용을 주간 보고 문구로 정리해 줘", "이 문장을 한 줄 헤드라인으로 줄여 줘" | `write-report-lines` |
| 경쟁사와 시장 질문 | "경쟁사는 구독 가격을 어떻게 하고 있어? sources 폴더 자료부터 봐 줘" | `competitor-brief` |
| Feature 정의 | "알림 쉬기 기능을 정의해 줘" | `define-feature` |
| User story 작성 | "이 기능을 user story로 나눠 줘" | `write-user-stories` |
| HTML 페이지 만들기 | "이 표를 한 장짜리 HTML 페이지로 만들어 줘" | `build-html-page` |
| 내보내기 전 검토 | 새 대화에서 "이 초안을 review-draft 스킬로 검토해 줘" | `review-draft` |

- 누가 읽는 문서인지와 무엇에 쓸지를 함께 말하면 되묻는 일이 줄어듭니다.
- 모델은 결과물을 먼저 내고, 그 뒤에 쓴 근거와 가정한 것, 확인이 필요한 것을 적습니다.
- 고칠 때는 "둘째 줄만"처럼 범위를 정해 주세요.

### HTML 페이지 검사하기

모델이 만든 페이지는 `outputs/` 폴더에 저장됩니다. 도구가 명령을 실행할 수 있으면 모델이 검사를 직접 돌리고, 아니면 아래 명령을 직접 돌립니다.

```powershell
python tools/check_html.py outputs/price.html
```

```
실패  outputs\price.html
  - 4번째 줄: 외부 주소를 불러옵니다 (<link>의 href: https://cdn.example.com/style.css). 다음 행동: 파일 안에 넣거나 빼세요. CSS와 스크립트는 <style>, <script> 안에 쓰고 그림은 SVG로 그립니다.
  - 7번째 줄의 <div> 태그가 닫히지 않았습니다. 다음 행동: 짝이 되는 </div>를 넣으세요.
  · [확인 필요] 1곳이 남았습니다 (줄: 9). 내보내기 전에 값을 확인해 채우세요.
  · <html>에 lang이 없습니다. <html lang="ko">로 쓰면 한글 줄바꿈과 읽어 주기가 맞게 됩니다.
페이지 전체를 다시 쓰지 말고 실패한 곳만 고친 뒤 이 검사를 다시 돌리세요.
```

| 표시 | 뜻 |
|---|---|
| `-`로 시작하는 줄 | 실패. 고쳐야 합니다. 외부 주소를 불러옴, UTF-8이 아님, `<meta charset>`이나 `<title>`이 없음, 태그의 짝이 맞지 않음 |
| `·`로 시작하는 줄 | 알림. 실패는 아닙니다. 남은 `[확인 필요]`, 채우지 않은 자리, 다른 사이트로 가는 링크의 수 |

실패한 줄을 그대로 모델에게 붙여 넣으면 됩니다. 한글이 깨져 보이면 [10. 한글이 깨질 때](#10-한글이-깨질-때)를 보세요.

검사는 구조만 봅니다. 인터넷 주소를 불러오는 태그와 CSS는 잡지만, 같은 폴더의 다른 파일을 불러오는 것, 폼 전송, 스크립트가 보내는 요청은 잡지 못합니다. 보기 좋은지와 내용이 맞는지는 브라우저로 열어 직접 확인하세요.

### 검토시키기

중요한 결과물은 내보내기 전에 한 번 검토시킵니다. 만든 모델이 아닌 다른 모델이나 새 대화에서 하는 편이 낫습니다.

> 이 초안을 review-draft 스킬로 검토해 줘. 요청은 "경쟁사 구독 가격 비교"였어.

출처가 없는 수치, 자료와 다른 값, 근거보다 센 단정, 빠진 항목을 심각도와 함께 알려 줍니다. 검토도 모델이 하는 일이라 놓칠 수 있습니다.

### 효과가 있는지 확인하기

10분이면 됩니다. 같은 요청을 두 번 해 봅니다.

1. 폴더 없이 한 번: 채팅 도구에서 폴더를 연결하지 않고 요청합니다.
2. 폴더를 바라보게 하고 한 번: 같은 요청을 새 대화에서 합니다.

볼 것은 세 가지입니다. 출처 없는 수치가 줄었는지, 형식이 예시와 비슷해졌는지, 요청하지 않은 내용이 줄었는지입니다. 차이가 없으면 시스템 프롬프트가 들어갔는지와 모델이 `AGENTS.md`를 읽었는지부터 확인하세요.

숫자로 비교하려면 [평가 가이드 9장](eval-guide.md#9-업무용-템플릿-재기)의 방법을 쓰세요. 지어낸 자료와 요청 12개를 두 폴더에서 붙여 넣고, 받은 답을 저장하면 세어 줍니다.

### 갱신하기

코딩용과 같은 명령입니다. 직접 고친 파일은 그대로 두고 차이만 보여 주며, `examples/`는 건드리지 않습니다.

```powershell
python C:\open-model-kit\kit.py update .
```

0.4.0을 0.5.0으로 올리면 `AGENTS.md`와 스킬 네 개가 갱신됩니다.

```
  갱신함     .agents/skills/build-html-page/SKILL.md
  갱신함     .agents/skills/competitor-brief/SKILL.md
  갱신함     .agents/skills/review-draft/SKILL.md
  갱신함     .agents/skills/write-report-lines/SKILL.md
  갱신함     AGENTS.md
```

바뀌는 내용은 네 가지입니다. 어느 스킬을 쓸지 가르는 기준, 짧은 사실 질문에는 틀 없이 답하기, 자료를 열지 못했을 때 `읽지 못함`이라고 밝히기, HTML을 만들 때 견본의 `<style>` 블록을 그대로 쓰기입니다.

0.5.0을 0.5.1로 올리면 스킬 네 개(`review-draft`, `write-report-lines`, `competitor-brief`, `define-feature`)가 갱신됩니다. 숫자의 합이 적힌 합계와 다르면 숫자를 고치지 않고 `합계 불일치`로 알리고, 검토 지적과 열린 질문에 번호가 붙습니다. 예시 파일은 갱신하지 않으므로, `examples\feature-definition.md`의 `[열린 질문]` 아래 줄은 직접 `1.`로 바꾸면 됩니다.

0.5.1을 0.5.2로 올리면 스킬 세 개(`define-feature`, `write-user-stories`, `review-draft`)가 갱신됩니다. 기능 정의와 user story가 한 대상을 답 전체에서 한 이름으로 부르고, 검토는 한 대상을 두 이름으로 불러 서로 다른 것으로 읽힐 수 있는 곳을 `용어 불일치`로 지적합니다. 업무용 측정 보고서의 머리에는 측정 폴더의 이름이 적힙니다.

### 업무용 템플릿의 한계

- 규칙과 스킬은 안내일 뿐이라 모델이 어길 수 있습니다. 코딩용의 커밋 관문처럼 프로그램이 막아 주는 것은 HTML 검사뿐이고, 그 검사도 돌려야 동작합니다.
- 모델이 경쟁사 정보를 지어낼 수 있습니다. 출처가 붙지 않은 수치는 쓰지 말고, 붙은 출처도 중요한 것은 직접 열어 보세요.
- 웹 검색을 쓰면 검색어가 밖으로 나갑니다. 규칙에 내부 정보를 검색어에 넣지 말라고 적어 두었지만 모델이 어길 수 있으니, 미공개 제품 이름이나 내부 수치가 든 요청은 웹 검색을 끄고 하세요.
- `sources/` 폴더가 git 저장소 안에 있으면 넣은 문서가 커밋됩니다. 밖으로 나가면 안 되는 문서는 직접 관리하세요.
- 모델이 만든 HTML의 모양은 모델 실력에 달려 있습니다. 견본 페이지로 글꼴과 색은 맞출 수 있지만 세련된 정도까지 올려 주지는 못합니다.
- 실제 회사 모델과 채팅 도구에서는 아직 확인하지 못했습니다.

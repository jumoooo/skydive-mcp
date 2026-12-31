[English](README.md) | [한국어](README.ko.md)

# Windows와 Mac용 Skydive MCP

Claude Code나 Codex가 Skydive 앱에 작업을 맡기고, 결과를 확인한 뒤 앱을 닫을 수 있게 하는 로컬 MCP 서버입니다.
화면에 있는 실제 앱을 조작하며, 이미 로그인해 둔 ChatGPT/Skydive 세션을 그대로 사용합니다.
비공식 프로젝트입니다. OpenAI와 관련이 없으며 공식 Skydive API를 사용하지 않습니다.

> **Mac 지원은 실험용입니다.** 쓰려면 수정이 필요할 수 있습니다.

> **Windows 시험판 v0.2.0-rc.2:** [팀원 설치·확인·복구 안내](PILOT.ko.md). 소수 개발자의 감독하 시험용입니다. [검증 범위](VALIDATION.md)를 함께 확인하세요.

| 운영체제 | 상태 | 설치 |
|---|---|---|
| Windows(WSL에서 Claude Code나 Codex 실행) | 실제 PC에서 사용해 봄 | [Windows 안내](win/README.ko.md) |
| Mac(같은 Mac에서 Claude Code나 Codex 실행) | **실험용, 실제 Mac에서 실행한 적 없음** | [Mac 안내](mac/README.ko.md) |

## 이 MCP의 목적

Claude Code와 Codex는 명령을 실행하고 파일을 고칠 수 있지만, 화면에서만 조작할 수 있는 데스크톱 앱은 다루기 어렵습니다.
이 서버를 쓰면 그런 화면 작업을 Skydive에 맡기고 결과까지 확인하게 할 수 있습니다. 요청을 Skydive에 직접 옮겨 적고 결과를 다시 알려 줄 필요가 없습니다.

결과를 화면이나 파일로 확인할 수 있는 짧은 작업에 알맞습니다. 명령, 파일 편집, API로 할 수 있는 일이라면 그 방법을 쓰는 편이 낫습니다.

## 사용 예시

**웹에서 저장한 주문이 Windows 앱에도 정말 나타날까요?**

작은 가게를 운영한다고 해 보겠습니다. 주문은 웹 페이지로 들어오고, 직원은 Windows에 설치한 주문 관리 앱에서 주문을 봅니다.
Claude Code가 둘을 연결하는 코드를 고쳤고 테스트도 통과했습니다. 하지만 실제 주문이 Windows 앱까지 가는지는 두 화면을 직접 써 봐야 알 수 있습니다.

**이 MCP가 없으면** 사용자가 브라우저에서 테스트 주문을 저장하고, Windows 앱으로 창을 바꿔 새로고침을 누르고, 주문이 있는지 찾아본 뒤 Claude Code에 설명해야 합니다.

**이 MCP가 있으면** 한 번만 요청하면 됩니다.

> 주문 페이지와 Windows 주문 관리 앱을 둘 다 열어 뒀어. skydive 도구로 웹 페이지에서 "사과 3개" 테스트 주문을 저장해 줘. 그다음 주문 관리 앱으로 창을 바꿔서 새로고침을 누르고, 그 주문이 나타나는지 캡처로 확인해 줘. 다른 창은 건드리지 마.

그러면 다음과 같이 진행됩니다.

1. Claude Code가 Skydive에 요청을 보냅니다. Windows가 승인 창을 띄우면 사용자가 승인합니다.
2. Skydive가 브라우저 창에서 주문을 입력하고 저장합니다.
3. Skydive가 Windows 주문 관리 앱으로 창을 바꾸고 새로고침을 누릅니다.
4. Claude Code가 주문 관리 앱 창을 캡처해서 "사과 3개"가 보이는지 확인합니다.
5. Claude Code가 확인한 내용을 기록하고 Skydive를 닫은 뒤 결과를 알려 줍니다.

> 웹 페이지에서는 주문을 저장했지만, 새로고침한 뒤에도 Windows 앱에는 나타나지 않습니다. 목록의 마지막 주문은 어제 주문입니다.

테스트는 통과했지만 실제 화면에는 주문이 나타나지 않는다는 것을 알 수 있습니다. Claude Code가 코드를 다시 살펴보고 같은 방법으로 한 번 더 확인할 수 있습니다.

작업이 성공했는지는 서버가 스스로 알지 못합니다. 그래서 요청할 때 무엇을 확인할지 함께 적습니다.
가게와 메시지는 설명하려고 만든 예시이며, 이렇게 두 앱을 오가는 확인은 아직 테스트하지 않았습니다. 직접 해 볼 때는 [Windows 안내](win/README.ko.md#처음-사용하기)의 메모장 예제부터 시작합니다.

## Playwright와의 차이

- [Playwright](https://playwright.dev/)는 브라우저 안에서 일합니다. 웹 페이지만 다룬다면 더 빠르고 반복하기도 쉽습니다.
- Skydive는 컴퓨터 화면에서 일합니다. 그래서 브라우저뿐 아니라 데스크톱 앱도 다룰 수 있습니다.

그래서 위의 예시처럼 웹 페이지와 Windows 앱을 함께 확인하는 복합 테스트에 쓸 수 있습니다. Playwright만으로는 웹 부분만 할 수 있습니다.
Windows PC 한 대에서 몇 번 측정했을 때 짧은 메모장 작업은 34~93초, Playwright로 한 비슷한 웹 작업은 약 10초가 걸렸습니다.

## 설치

코드와 의존성을 받은 뒤 사용하는 컴퓨터에 맞는 안내를 따릅니다. Windows에서는 WSL에서 실행합니다.

```bash
git clone --branch v0.2.0-rc.2 https://github.com/jumoooo/skydive-mcp.git ~/skydive-mcp
cd ~/skydive-mcp
uv sync --locked
```

- **Windows**: Windows로 복사할 파일, 등록, 처음 사용하기, 문제 해결은 [win/README.ko.md](win/README.ko.md)에 있습니다.
- **Mac(실험용)**: 권한, 등록, 아직 확인해야 할 것은 [mac/README.ko.md](mac/README.ko.md)에 있습니다.

폴더 전체를 함께 둡니다. `win/`이나 `mac/`만 따로 떼어 쓸 수는 없습니다.

**이전 버전을 Windows에 설치했다면** 보조 파일의 위치가 `win/`으로 바뀌었습니다. `server.py`의 위치가 같고 환경 변수는 Windows 폴더에 복사해 둔 파일을 가리키므로, 등록한 설정은 그대로 두어도 됩니다. 열려 있는 작업을 끝내거나 취소하고 [버전 고정 업데이트 절차](PILOT.ko.md#업데이트와-되돌리기)를 따라 Windows 보조 파일 7개를 모두 다시 복사한 뒤 클라이언트를 다시 시작합니다.

## 도구

두 운영체제에서 같은 도구 다섯 개를 씁니다.

| 도구 | 하는 일 |
|---|---|
| `skydive_run` | 필요하면 Skydive를 열고, 작업 하나를 보낸 뒤 `task_id`를 돌려줍니다. |
| `skydive_status` | 현재 작업과 보조 프로그램의 상태를 보여 줍니다. 아무것도 실행하지 않습니다. |
| `skydive_observe` | 창 목록을 보여 주거나, 선택한 영역의 이미지를 돌려줍니다. |
| `skydive_finish` | 결과를 기록하고 이 서버가 연 Skydive를 닫습니다. |
| `skydive_cancel` | 이 서버가 연 Skydive를 닫고 작업을 취소로 기록합니다. |

- 보통 실행, 관찰, 확인, 종료 순서로 씁니다.
- `skydive_run`이 성공했다는 것은 요청을 보냈다는 의미이지 작업이 끝났다는 의미가 아닙니다. 결과는 클라이언트가 화면이나 파일을 보고 판단합니다.
- 한 번에 작업 하나만 열 수 있습니다. 요청이 전달됐는지 확실하지 않으면 서버가 다시 보내지 않습니다.
- 취소해도 Skydive가 이미 바꾼 것은 되돌아가지 않습니다.
- 앱 실행 요청을 보내기 전에 보조 프로그램 시작이 실패했다면, 취소할 때 같은 시작 절차를 반복하지 않고 예약을 해제합니다. 앱 실행이나 전송 응답이 유실됐다면 보조 프로그램을 확인한 뒤 예약을 해제합니다.

## Windows와 Mac의 차이

| | Windows | Mac(실험용) |
|---|---|---|
| 클라이언트를 실행하는 곳 | WSL | 같은 Mac |
| 승인할 권한 | Windows UAC 창 | 손쉬운 사용, 화면 기록 |
| 요청문 | 최대 8,000자, 여러 줄 가능 | 한 줄, 최대 500자(일부 이모지는 두 자로 계산) |
| 제한 시간 | 30초에서 30분까지, 기본 5분 | 같음 |
| 영역 좌표 | 화면 픽셀 | 화면 포인트 |
| 선택한 창의 이미지 | 그 위치에 보이는 화면(위에 겹친 창 포함) | 선택한 창만 |
| 두 화면에 걸친 창 | 창의 중심이 있는 화면만 캡처 | 거부합니다. 한 화면 안의 영역을 선택해야 합니다. |

## 파일

| 경로 | 역할 |
|---|---|
| [server.py](server.py) | MCP 서버: 도구, 공용 잠금, 기록 |
| [platform_bridge.py](platform_bridge.py) | 실행한 컴퓨터에 맞춰 `win/`이나 `mac/`을 선택 |
| [win/](win/) | Windows 연결, 보조 스크립트, 설정 예시 |
| [mac/](mac/) | Mac 연결, 보조 프로그램, 설정 예시(실험용) |
| [VALIDATION.md](VALIDATION.md) | 테스트한 것과 하지 않은 것 |

## 테스트

```bash
uv run --locked python -m unittest discover -v -p 'test_*.py'
uv run --locked python test_bridge.py
```

화면 조작을 흉내 내어 검사하며 Skydive에 작업을 보내지 않습니다. 이 테스트를 통과해도 실제 Mac에서 동작한다는 의미는 아닙니다.

## 출처와 라이선스

[MIT](LICENSE). 작업을 예약하는 방법과, 전달이 확실하지 않으면 다시 보내지 않는 원칙은 [gulbaki/skydive-mcp](https://github.com/gulbaki/skydive-mcp)에서 참고했습니다.
Mac 버전은 Skydive의 버튼을 찾고, 앱을 시작하고, 글을 보내는 규칙도 이 프로젝트의 것을 고쳐서 사용합니다. 저작권과 MIT 고지는 [mac/THIRD_PARTY_NOTICES.md](mac/THIRD_PARTY_NOTICES.md)에 있습니다.

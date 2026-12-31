[← 전체 플랫폼](../README.ko.md)

[English](README.md) | [한국어](README.ko.md)

# Windows와 WSL용 Skydive MCP

WSL에서 실행하는 Claude Code나 Codex가 Windows의 Skydive 앱에 작업을 한 번에 하나씩 맡기고, 결과를 확인한 뒤 앱을 닫을 수 있게 하는 로컬 MCP 서버입니다.
Windows UI Automation으로 실제 앱을 조작하며, 이미 로그인해 둔 ChatGPT/Skydive 세션을 그대로 사용합니다.
비공식 프로젝트입니다. OpenAI와 관련이 없으며 공식 Skydive API를 사용하지 않습니다.

> **Windows 시험판 v0.2.0-rc.1:** 팀원에게 전달할 때는 [팀 시험판 안내](../PILOT.ko.md)의 설치·확인·복구 절차부터 읽어 주세요.

## 이 MCP의 목적

WSL에서 실행하는 Claude Code와 Codex는 명령을 실행하고 파일을 고칠 수 있지만, 화면에서만 조작할 수 있는 Windows 앱은 다루기 어렵습니다.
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
가게와 메시지는 설명하려고 만든 예시이며, 이렇게 두 앱을 오가는 확인은 아직 테스트하지 않았습니다. 직접 해 볼 때는 [처음 사용하기](#처음-사용하기)의 메모장 예제부터 시작합니다.

## Playwright와의 차이

- [Playwright](https://playwright.dev/)는 브라우저 안에서 일합니다. 웹 페이지만 다룬다면 더 빠르고 반복하기도 쉽습니다.
- Skydive는 Windows 화면에서 일합니다. 그래서 브라우저뿐 아니라 데스크톱 앱도 다룰 수 있습니다.

그래서 위의 예시처럼 웹 페이지와 Windows 앱을 함께 확인하는 복합 테스트에 쓸 수 있습니다. Playwright만으로는 웹 부분만 할 수 있습니다.
PC 한 대에서 몇 번 측정했을 때 짧은 메모장 작업은 34~93초, Playwright로 한 비슷한 웹 작업은 약 10초가 걸렸습니다.

## 필요한 것

- WSL이 설치된 Windows. WSL에서 `powershell.exe`를 실행할 수 있고 `/mnt/c`로 Windows 드라이브에 접근할 수 있어야 합니다.
- Skydive가 포함된 Windows용 ChatGPT 데스크톱 앱. 설치하고 로그인해 두어야 합니다. 코드는 `OpenAI.Codex`라는 패키지를 찾습니다.
- 영어로 표시되는 Skydive 화면. 이유는 [동작과 제한](#동작과-제한)에 있습니다.
- 관리자 권한이 있는 Windows 계정. 보조 프로그램인 `helper.ps1`에 관리자 권한이 필요해서 Windows가 UAC 창으로 승인을 요청합니다. 다른 계정으로 승인하면 서버가 보조 프로그램을 찾지 못합니다.
- WSL에 설치한 [uv](https://docs.astral.sh/uv/getting-started/installation/)와 Python 3.11 이상.
- WSL 안에서 실행하는 Claude Code 또는 Codex.

2026-12-30에 Windows 패키지 `OpenAI.Codex_26.1218.14179.0`에서 테스트했습니다.

## 설치

모든 명령은 WSL 터미널에서 실행합니다. `YOUR_WSL_USER`와 `YOUR_WINDOWS_USER`는 본인의 사용자 이름으로 바꿉니다.

### 1. 코드와 의존성 받기

```bash
git clone --branch v0.2.0-rc.1 https://github.com/jumoooo/skydive-mcp.git ~/skydive-mcp
cd ~/skydive-mcp
uv sync --locked
```

### 2. Windows 파일 복사

서버는 WSL에서 실행되지만 Skydive를 조작하는 부분은 Windows PowerShell에서 실행됩니다. 여기에 필요한 파일 일곱 개를 Windows 폴더 하나에 함께 넣습니다.

Windows 사용자 폴더 이름을 모르면 다음 명령으로 로컬 앱 데이터 경로를 확인합니다.

```bash
powershell.exe -NoProfile -Command '$env:LOCALAPPDATA'
```

그다음 파일을 복사합니다.

```bash
WIN_DIR="/mnt/c/Users/YOUR_WINDOWS_USER/AppData/Local/SkydiveMcp"
mkdir -p "$WIN_DIR"
cp win/client.ps1 win/helper.ps1 win/lifecycle.ps1 win/windows.ps1 win/pipe-common.ps1 win/text-common.ps1 win/CaptureNative.cs "$WIN_DIR/"
```

### 3. 서버 등록

`SKYDIVE_WINDOWS_CLIENT`에는 `client.ps1`의 전체 Windows 경로를 넣습니다. 서버는 같은 폴더에서 `helper.ps1`을 찾습니다. 두 클라이언트 중 하나만 등록해도 되고 둘 다 등록해도 됩니다.

**Claude Code**

```bash
claude mcp add --scope user skydive \
  -e 'SKYDIVE_WINDOWS_CLIENT=C:\Users\YOUR_WINDOWS_USER\AppData\Local\SkydiveMcp\client.ps1' \
  -- "$HOME/skydive-mcp/.venv/bin/python" "$HOME/skydive-mcp/server.py"
```

같은 설정을 JSON으로 적은 예시가 [claude-config.json](claude-config.json)에 있습니다.

**Codex**

`~/.codex/config.toml`에 다음 내용을 추가합니다. [codex-config.toml](codex-config.toml)에도 같은 내용이 있습니다.

```toml
[mcp_servers.skydive]
command = "/home/YOUR_WSL_USER/skydive-mcp/.venv/bin/python"
args = ["/home/YOUR_WSL_USER/skydive-mcp/server.py"]
startup_timeout_sec = 20
tool_timeout_sec = 120

[mcp_servers.skydive.env]
SKYDIVE_WINDOWS_CLIENT = 'C:\Users\YOUR_WINDOWS_USER\AppData\Local\SkydiveMcp\client.ps1'
```

### 4. 연결 확인

Claude Code나 Codex를 다시 시작하고 `skydive_status`를 호출해 달라고 요청합니다. 이 호출은 Skydive나 보조 프로그램을 실행하지 않습니다. 실행 중인 것이 없으면 `helper.status`가 `standby`로 나옵니다.

### 업데이트

열려 있는 작업을 먼저 끝내거나 취소합니다. 아래 명령을 실행하고 2단계를 다시 한 다음 클라이언트를 다시 시작합니다. 실행 중인 서버는 바뀐 코드를 다시 읽지 않습니다.

```bash
cd ~/skydive-mcp
git fetch --tags origin
git switch --detach v0.2.0-rc.1
uv sync --locked
```

## 처음 사용하기

Skydive가 열려 있으면 닫고, Claude Code나 Codex에 다음과 같이 요청합니다.

> skydive 도구로 메모장을 열고 "hello from skydive"라고 입력해 줘. 파일은 저장하지 마. 끝내기 전에 캡처로 결과를 확인해 줘.

클라이언트는 다음 순서로 도구를 호출합니다.

```text
skydive_run(prompt="Open Notepad and type: hello from skydive. Do not save the file.")
  -> task_id
skydive_observe(task_id)
  -> list of windows, no image
skydive_observe(task_id, window={"handle": ..., "pid": ..., "started": "..."})
  -> image of the chosen window
skydive_finish(task_id, outcome="verified", evidence="Notepad shows: hello from skydive")
  -> Skydive closed, record saved
```

1. 처음에는 보조 프로그램이 실행 중이 아니므로 Windows가 UAC 창을 띄웁니다. 1분 안에 승인합니다.
2. Skydive가 열리고 작업을 받습니다. 글자가 입력되는 동안에는 키보드와 마우스를 건드리지 않습니다.
3. 첫 번째 `skydive_observe`는 창 목록을 돌려줍니다. 클라이언트가 원하는 창의 `target` 객체를 `window`에 넣어 다시 호출하면 이미지를 받습니다.
4. `skydive_finish`가 Skydive를 닫습니다. 도중에 멈추려면 `skydive_cancel`을 사용합니다.

## 도구

| 도구 | 인자 | 하는 일 |
|---|---|---|
| `skydive_run` | `prompt`(1자 이상 8,000자 이하), `ttl_seconds`(30 이상 1,800 이하, 기본값 300), `reuse_existing`(기본값 `false`) | 필요하면 보조 프로그램과 Skydive를 실행하고, 작업 하나를 전송한 뒤 `task_id`를 돌려줍니다. |
| `skydive_status` | 없음 | 현재 작업과 보조 프로그램의 상태를 보여 줍니다. 아무것도 실행하지 않습니다. |
| `skydive_observe` | `task_id`, `screenshot`(기본값 `true`), `capture_mode`(`window`, `region`, `monitor` 중 하나), `window`, `region` | Skydive의 UI 정보를 읽습니다. 창 목록이나 선택한 영역의 이미지를 돌려줍니다. |
| `skydive_finish` | `task_id`, `outcome`(`verified`, `failed`, `unverified` 중 하나), `evidence` | 결과를 기록하고 이 서버가 실행한 Skydive 프로세스를 닫습니다. |
| `skydive_cancel` | `task_id`, `reason`(선택) | 이 서버가 실행한 Skydive 프로세스를 닫고 작업을 취소로 기록합니다. |

## 동작과 제한

### 작업

- 작업은 한 번에 하나만 열 수 있습니다. Claude Code와 Codex를 같은 WSL 사용자로 실행하면 이 작업을 함께 사용합니다.
- `skydive_run`의 성공은 글이 전송되었음을 나타낼 뿐이고, 작업이 끝났는지는 알려 주지 않습니다. Skydive의 완료 상태는 알 수 없으므로 `native_completion`은 항상 `unknown`입니다. `verified`는 `skydive_finish`를 호출한 클라이언트의 판단입니다.
- 글을 보내기 전에 전송 시도를 디스크에 기록합니다. 결과가 불확실해도 서버가 다시 보내지 않습니다. `skydive_status`나 `skydive_observe`로 확인한 뒤 작업을 끝내거나 취소합니다.
- 취소해도 Skydive가 이미 바꾼 내용은 되돌아가지 않습니다. 앱을 닫았다고 해서 OpenAI 서버 쪽 작업까지 멈췄다고 볼 수는 없습니다.

### 제한 시간과 종료

- `ttl_seconds`가 지나면 MCP 클라이언트의 연결이 끊겼더라도 보조 프로그램이 직접 실행한 Skydive 프로세스를 닫습니다. 결과를 확인할 시간까지 넉넉하게 잡습니다.
- Skydive가 이미 열려 있으면 `skydive_run`은 시작을 거절합니다. `reuse_existing=true`를 지정하면 열려 있는 창을 사용하고, 끝난 뒤에도 닫지 않습니다.
- ChatGPT 앱은 닫지 않습니다.
- 작업을 끝내거나 취소하면 보통 보조 프로그램도 종료됩니다. 작업이나 요청이 없는 상태로 60초가 지나면 종료됩니다. 활성 작업이나 종료 실패로 남은 예약이 있으면 유지됩니다. 다시 실행할 때는 UAC 창이 다시 나타납니다. 작업을 끝내거나 취소할 때도 보조 프로그램이 필요합니다.
- 보조 프로그램을 강제로 종료하거나 Windows가 멈추면, 보조 프로그램이 다시 실행될 때까지 제한 시간이 적용되지 않습니다.

종료 실패는 `session.cleanup_error`에 남고 30초 간격으로 재시도합니다. 상태 조회와 즉시 취소 재시도가 가능합니다. `launch_unconfirmed`는 앱 종료 확인을 뜻하지 않습니다. [복구 안내](../PILOT.ko.md#실패-시-복구)를 확인하세요.

### 글 전송

- 코드는 Skydive의 영어 화면 문구인 `Control computer`, `Stop Skydive`, `Expand voice input`과 입력란 안내 문구 `Enter to share your screen and send`를 찾습니다. 컨트롤 ID `Rest`와 `TaskText`도 확인합니다. 표시 언어가 다르거나 앱 업데이트로 이 값이 바뀌면 오류를 내고 전송을 멈춥니다.
- 안내 문구에 나온 대로, 작업을 전송하면 화면이 Skydive에 공유됩니다.
- Skydive 입력란에 이미 있는 글은 덮어쓰지 않습니다. 이때는 전송을 거절합니다.

### 캡처

- `skydive_observe`를 기본값으로 호출하면 이미지를 찍지 않습니다. Skydive만이 아니라 모든 앱의 창 가운데 화면에 보이고 제목이 있는 창을 목록으로 돌려줍니다.
- `window`는 선택한 창에서 화면에 보이는 클라이언트 영역을 캡처합니다. 창이 여러 모니터에 걸쳐 있으면 창의 중심이 있는 모니터에 맞춰 자르고 `clipped`로 표시합니다.
- `region`은 `left`, `top`, `width`, `height`를 물리 화면 픽셀로 받습니다. 영역은 모니터 하나 안에 들어가야 합니다. 시작 좌표는 음수여도 됩니다.
- `monitor`는 Skydive가 있는 모니터 전체를 캡처합니다.
- 이미지는 한 변에 8,192픽셀, 전체 약 1,670만 픽셀까지 찍을 수 있습니다. 캡처에 실패해도 더 넓은 영역으로 바꾸어 찍지 않습니다.
- 캡처는 화면을 그대로 복사합니다. 선택한 영역에 겹친 알림이나 다른 창도 이미지에 들어가며, 이미지는 MCP 클라이언트에 전달됩니다.

## 기록 위치

| 위치 | 내용 |
|---|---|
| `~/.local/state/skydive-mcp/active.json` | 열려 있는 작업과 요청문 |
| `~/.local/state/skydive-mcp/<task_id>.json` | 끝내거나 취소한 작업의 요청문, 캡처 정보, 결과와 근거 |
| `~/.local/state/skydive-mcp/<task_id>-<id>.jpg` | 캡처한 이미지 |
| `%LOCALAPPDATA%\SkydiveMcp\session.json` | 보조 프로그램의 최근 세션. 작업 ID, 프로세스, 제한 시간, 종료 이유 |

요청문과 이미지는 사용자의 컴퓨터에 저장되며 자동으로 삭제되지 않습니다. 오래된 파일은 열려 있는 작업이 없을 때 직접 지웁니다.
WSL 쪽 폴더를 바꾸려면 서버의 환경 변수 `SKYDIVE_STATE_DIR`을 설정합니다. 두 클라이언트에 같은 값을 넣어야 합니다.

## 문제 해결

`skydive_run`이 실패하면 작업은 대개 열린 채로 남습니다. 원인을 해결하고 `skydive_cancel`을 호출한 뒤 다시 시도합니다.

| 메시지에 포함된 문구 | 해결 방법 |
|---|---|
| `Set SKYDIVE_WINDOWS_CLIENT to the absolute Windows path of client.ps1.` | 환경 변수가 서버에 전달되지 않았습니다. 등록 내용을 고치고 클라이언트를 다시 시작합니다. |
| `Invalid Windows response` | 경로가 맞는지, 파일 일곱 개가 모두 Windows 폴더에 있는지 확인합니다. |
| `Administrator helper did not become available.` | 복사한 파일을 확인하고, 지금 로그인한 Windows 계정으로 UAC를 승인합니다. |
| `Bridge interrupted; outcome unknown.` | 처리 시간이 초과되었습니다. UAC 창에 65초 안에 응답하지 않아도 나타납니다. 먼저 `skydive_status`를 확인합니다. |
| `Another Claude/Codex request is operating Skydive` | 다른 호출을 처리하는 중입니다. 기다렸다가 `skydive_status`를 확인합니다. |
| `remains reserved. Inspect then finish/cancel it first.` | 이전 작업이 아직 열려 있습니다. 메시지에 나온 ID의 작업을 끝내거나 취소합니다. |
| `Skydive is already open.` | Skydive를 닫거나 `reuse_existing=true`를 사용합니다. |
| `Installed ChatGPT package not found.` | 지금 로그인한 Windows 계정에 ChatGPT 데스크톱 앱을 설치합니다. |
| `Skydive did not expose a ready composer` | Skydive를 직접 열어 로그인되어 있는지, 입력란이 보이는지 확인합니다. |
| `Skydive input submission contract changed.` | 입력란 안내 문구가 예상한 영어 문구와 다릅니다. 표시 언어나 앱 버전이 다를 수 있습니다. |
| `Existing Skydive draft preserved` / `Skydive input is read-only` | Skydive 입력란에 있는 글을 지웁니다. |
| `Release modifier keys before submission.` | Shift, Ctrl, Alt, Windows 키 중 하나가 눌려 있었습니다. 키에서 손을 뗍니다. |
| `Selected window changed or is unavailable` | `window` 없이 `skydive_observe`를 호출하고 창을 다시 선택합니다. |
| `No matching active Skydive reservation.` | 제한 시간이 지났을 수 있습니다. `skydive_finish`나 `skydive_cancel`로 작업을 닫습니다. |

`skydive_status`가 알려 주는 보조 프로그램의 상태는 세 가지입니다. 꺼져 있고 열린 작업이 없으면 `standby`, 꺼져 있는데 작업이 열려 있으면 `unavailable_with_task`, 그 밖의 연결 문제는 `error`입니다.

## 테스트

아래 테스트는 Skydive에 작업을 전송하지 않습니다.

```bash
cd ~/skydive-mcp
.venv/bin/python test_lifecycle.py
.venv/bin/python test_bridge.py
```

- `test_lifecycle.py`는 Windows 쪽 응답을 가짜로 바꿔 놓고 잠금, 작업 상태, 캡처 규칙을 검사합니다.
- `test_bridge.py`는 도구 5개와 상태 응답을 검사하며 앱을 실행하지 않습니다. 설정된 `SKYDIVE_WINDOWS_CLIENT`와 `SKYDIVE_STATE_DIR`를 서버에 전달합니다. Windows 클라이언트 경로가 없으면 `configuration_error`를 표시합니다.

`test_windows.ps1`은 Windows PowerShell에서 글 비교를 검사하고, 잘못된 캡처 요청을 거절하는지 확인합니다.

```bash
cp win/test_windows.ps1 "/mnt/c/Users/YOUR_WINDOWS_USER/AppData/Local/SkydiveMcp/"
powershell.exe -NoProfile -ExecutionPolicy RemoteSigned -File 'C:\Users\YOUR_WINDOWS_USER\AppData\Local\SkydiveMcp\test_windows.ps1'
```

[test_lifecycle.ps1](test_lifecycle.ps1)은 실행 불확실성, 종료 실패·재시도, 프로세스 신원, 중복 전송 방지, 유휴 종료를 모의 프로세스·시계로 검사합니다. 저장소 루트에서 Windows PowerShell의 `-ExecutionPolicy RemoteSigned -File win\test_lifecycle.ps1`로 실행합니다. 실제 데스크톱을 조작하지 않습니다.


## 파일 구성

| 파일 | 역할 |
|---|---|
| [server.py](../server.py) | WSL에서 실행되는 MCP 서버. 도구, 공유 잠금, 기록, 보조 프로그램 실행 |
| [client.ps1](client.ps1) | 서버의 요청 하나를 보조 프로그램에 전달 |
| [helper.ps1](helper.ps1) | 관리자 권한으로 실행되는 보조 프로그램. Windows named pipe로 요청을 받음 |
| [lifecycle.ps1](lifecycle.ps1) | Skydive 실행과 종료, 제한 시간 적용 |
| [windows.ps1](windows.ps1) | Skydive UI 읽기와 글 전송 |
| [CaptureNative.cs](CaptureNative.cs) | 창 목록 조회와 화면 캡처 |
| [pipe-common.ps1](pipe-common.ps1), [text-common.ps1](text-common.ps1) | 파이프 통신과 글 비교에 쓰는 공통 함수 |
| [claude-config.json](claude-config.json), [codex-config.toml](codex-config.toml) | 클라이언트 설정 예시 |
| [test_lifecycle.py](../test_lifecycle.py), [test_bridge.py](../test_bridge.py), [test_windows.ps1](test_windows.ps1) | 테스트 |

## 참고한 프로젝트와 자료

작업을 예약해 두는 것과 전송 결과가 불확실할 때 다시 보내지 않는 것은 MIT 라이선스로 공개된 macOS용 실험 서버 [gulbaki/skydive-mcp](https://github.com/gulbaki/skydive-mcp)에서 아이디어를 얻었습니다. 코드는 복사하지 않았습니다.

관련 자료:

- [Meet Skydive](https://openai.com/index/meet-skydive/) (OpenAI)
- [Using Skydive on Mac and Windows](https://help.openai.com/en/articles/20001745-using-skydive-on-mac-and-windows) (OpenAI Help Center)
- [Claude Code의 MCP 설정](https://code.claude.com/docs/en/mcp)
- [Codex의 MCP 설정](https://learn.chatgpt.com/docs/extend/mcp?surface=cli)
- [MCP Python SDK](https://py.sdk.modelcontextprotocol.io/)
- [Windows UI Automation 보안 개요](https://learn.microsoft.com/en-us/windows/win32/winauto/uiauto-securityoverview)

## 라이선스

[MIT](../LICENSE)

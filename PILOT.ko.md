# Windows 팀 시험판 — v0.2.0-rc.2

Windows + WSL을 쓰는 개발자 1~2명이 직접 지켜보며 시험하는 용도입니다. 회사 전체 배포, 무인 실행, 중요한 업무를 맡길 수준으로 검증된 버전은 아닙니다. Mac은 코드와 모의 테스트만 있으며 실기기 검증 전입니다.

## 시작 조건

- 같은 PC의 Windows ChatGPT 앱에서 Skydive를 직접 열고 사용할 수 있어야 합니다. 설치만으로 이용 권한이 생기지는 않습니다. 계정·지역별 이용 조건은 [OpenAI 안내](https://learn.chatgpt.com/docs/features/skydive)를 확인하세요.
- Windows 관리자 계정과 그 계정으로 승인하는 UAC, WSL의 `powershell.exe` 실행, 영어 Skydive UI가 필요합니다. 일반 Windows Python, 다른 계정으로 승인하는 UAC는 지원하지 않습니다.
- 실행 중 화면을 지켜볼 사람이 있어야 합니다. 먼저 메모장 새 문서로 시험합니다.

## 버전 고정 설치

WSL에서 새 폴더에 받습니다. 이미 쓰는 설치 폴더를 덮어쓰지 마세요.

```bash
git clone --branch v0.2.0-rc.2 https://github.com/jumoooo/skydive-mcp.git ~/skydive-mcp-pilot
cd ~/skydive-mcp-pilot
uv sync --locked
```

이후 [Windows 설치 안내](win/README.ko.md#2-windows-파일-복사)의 파일 복사와 MCP 등록을 진행합니다. 예제의 `~/skydive-mcp`와 `/home/YOUR_WSL_USER/skydive-mcp`는 이번에 받은 `skydive-mcp-pilot` 경로로 바꾸세요. `win/`만 따로 복사해서 서버를 실행할 수는 없습니다.

클라이언트를 다시 연결한 뒤 `skydive_status`에 `server_version: 0.2.0rc2`이 나오는지 확인합니다. 도우미가 꺼져 있으면 `helper.status: standby`가 정상입니다. 첫 실행 이후 도우미가 켜진 동안은 `helper.helper_version`도 같은 값이어야 합니다. 오래된 연결은 디스크 파일을 바꿔도 새 코드를 불러오지 않습니다.

## 첫 시험 요청

> skydive 도구로 메모장에 새 빈 탭이나 새 문서를 하나 만들고 SKYDIVE_TEAM_OK를 한 줄로 한 번만 입력해 줘. 기존 탭과 파일은 수정하거나 닫지 말고 저장도 하지 마. 요청이 전송됐는지 불확실하면 다시 보내지 마. 메모장 창을 선택해 캡처로 실제 문구를 확인하고, 확인 근거와 함께 finish해 줘. 테스트 문서는 남겨 둬.

통과 조건은 다음과 같습니다.

1. 상태가 비어 있고, 실행 요청을 한 번 보낸 뒤 `task_id`를 받습니다.
2. `observe(task_id)`로 창 목록을 받고, 메모장의 `target`만 선택해 다시 `observe`합니다. 기본 호출은 사진을 찍지 않습니다.
3. 실제 문구를 확인한 경우에만 `finish(outcome="verified", evidence=...)`합니다. 화면을 못 봤다면 `unverified`로 기록하거나 취소합니다.
4. 반환 기록에 `cleanup.cleanup: owned_process_exited`, `helper_cleanup: shutdown_acknowledged`가 있는지 확인하고, 상태 조회에서 작업이 비고 도우미가 `standby`인지 확인합니다. 종료 응답만으로 업무 성공을 판정하지 않습니다.
5. 새 테스트 문서가 남아 있는지 확인합니다. 기존 탭의 내용 보존까지 주장하려면 시험 전후 별도 비교가 필요합니다.

## 실패 시 복구

| 증상 | 처리 |
|---|---|
| UAC를 취소하거나 도우미 시작 실패 | `status`의 ID로 `cancel`. 앱 시작 전 실패라면 UAC를 다시 요구하지 않고 예약을 해제합니다. |
| 전송 시간 초과·연결 끊김 | 새 `run`을 보내지 말고 `status` → 같은 ID의 `observe` → `finish/cancel`. 재실행하면 작업이 중복될 수 있습니다. |
| `cleanup_error`, `phase: closing` | 도우미는 살아 있고 자동 정리를 30초 간격으로 다시 시도합니다. 오류 원인을 해결하고 같은 ID로 `cancel`하면 즉시 재시도합니다. `active.json`을 지워 예약을 우회하지 마세요. |
| `executable path mismatch` | `session.identity_diagnostic`의 실제 경로와 예상 경로를 비교합니다. 경로 검사를 끄지 말고 설치된 패키지와 실행 중인 앱을 확인하세요. |
| `process identity unavailable` | 프로세스 정보 조회에 실패한 상태입니다. `identity_diagnostic.query_error`를 확인합니다. v0.2.0-rc.2는 빈 `Get-Process.Path` 대신 Windows API로 경로를 확인하며, 정보를 못 읽었다고 다른 앱으로 단정하지 않습니다. |
| `different Windows desktop sessions` | 도우미와 Skydive의 Windows 세션이 다릅니다. 로그인한 실제 데스크톱에서 도우미를 실행하도록 원격 실행 구성을 확인합니다. |
| `ready composer` | `session.ui_diagnostic`에서 검사 오류와 보이는 컨트롤을 확인합니다. 입력창이 준비되지 않은 상태이며 아직 프롬프트를 보내지 않았습니다. |
| `cleanup: launch_unconfirmed` | 앱 시작 시도는 했지만 프로세스 신원을 기록하지 못했습니다. 예약은 닫혔으나 앱 종료는 확인되지 않았고 아무 프로세스도 강제 종료하지 않았습니다. Skydive가 남아 있는지 직접 확인하고 종료하세요. |
| `borrowed_process_preserved` | `reuse_existing=true`로 빌린 창은 그대로 남습니다. 작업 중단이 필요하면 그 창에서 직접 중단하세요. |
| 업데이트 후 버전이 다름 | 두 클라이언트 연결과 도우미를 모두 종료한 뒤 다시 연결합니다. 상태 파일을 지우거나 실행 중인 파일만 바꾸지 마세요. |

긴급 중단은 Skydive의 **Stop**을 사용합니다. [공식 안내](https://learn.chatgpt.com/docs/features/skydive)에 따르면 Windows에서는 Skydive 입력란 밖에서 1초 안에 Esc를 두 번 누르는 방법도 있습니다. 마우스나 키보드 사용으로 잠시 멈추더라도 다시 움직일 수 있습니다. MCP 취소는 이미 한 작업을 되돌리지 않으며 원격 처리 취소를 증명하지 않습니다.

## 화면과 기록의 범위

- Skydive 자체에 화면을 공유하는 경로와 MCP가 검증 사진을 Claude/Codex에 반환하는 경로는 별개입니다. MCP에서 메모장 창만 선택해도 Skydive의 화면 접근 범위를 제한하는 것은 아닙니다.
- Windows 캡처에는 선택 영역 위에 겹친 다른 창이나 알림이 포함될 수 있습니다. 기본 창 목록에도 다른 앱의 창 제목이 나타납니다. 실제 업무 화면 대신 시험용 화면으로 시작하세요.
- MCP는 요청 문구·결과·근거·사진을 `~/.local/state/skydive-mcp/`에 보관하며 자동 삭제하지 않습니다. 호출한 Claude/Codex도 반환한 내용을 받습니다. 해당 서비스와 조직의 데이터 정책은 별도로 적용됩니다.
- 공유할 것은 저장소와 릴리스 링크입니다. 개인 설정 파일, `session.json`, `active.json`, 작업 기록·사진·백업 폴더는 배포물에 넣지 않습니다. 공개 이슈에는 계정·문서·창 제목 등을 지운 오류 정보만 올립니다.

## 업데이트와 되돌리기

1. 두 클라이언트에서 새 작업을 시작하지 않도록 하고, 현재 ID를 `finish/cancel`합니다. 상태 조회에서 예약이 없고 도우미가 꺼진 것을 확인합니다. `cleanup_error`가 있으면 먼저 해결합니다.
2. 현재 `git rev-parse HEAD`를 기록하고 설치 폴더와 Windows의 7개 보조 파일을 개인 백업 폴더에 복사합니다. 상태·사진 백업은 공개하지 않습니다.
3. `git fetch --tags origin` 후 검토한 릴리스로 `git switch --detach v0.2.0-rc.2`하고 `uv sync --locked`합니다. 로컬 수정 때문에 전환이 거부되면 강제로 덮어쓰지 마세요.
4. [Windows 안내](win/README.ko.md)의 **7개 파일을 전부 다시 복사**합니다. WSL의 서버와 Windows 파일을 같은 버전으로 맞추세요. 기존 `session.json`은 삭제하거나 덮어쓰지 않습니다.
5. Claude/Codex 연결을 다시 시작하고 버전과 메모장 시험을 확인합니다.
6. 되돌릴 때도 작업과 도우미를 먼저 정리한 후, 기록한 이전 리비전으로 전환하고 의존성과 7개 파일을 함께 복원합니다. 이전 회차의 상태 파일로 현재 상태를 덮어쓰지 않습니다.

## 확대 배포 전 남은 검증

다른 팀원 PC에서 설치·UAC·첫 실행·종료·재연결을 확인해야 합니다. Mac, 여러 Windows 버전과 표시 언어, 장시간 업무, 실제 정전 상황은 검증되지 않았습니다. 자동 검사와 실제 확인 범위는 [VALIDATION.md](VALIDATION.md)에 기록합니다. Docker 테스트로 Mac/Windows의 실제 UI와 권한 검증을 대체할 수는 없습니다.

## 뮤즈 등 원격 클라이언트

Tailscale/SSH로 도구 목록과 상태를 읽었다는 사실만으로 화면 조작까지 검증된 것은 아닙니다. 기존 WSL MCP 서버와 같은 사용자·상태 폴더를 사용하고 Windows 도우미는 실제 로그인한 데스크톱에서 실행돼야 합니다. UAC 승인이 필요할 수 있습니다. 이 버전의 로컬 Codex 시험에서는 열린 Skydive의 경로 확인과 메모장 입력·캡처·정리가 성공했지만 뮤즈의 원격 경로는 별도로 확인해야 합니다.

[← 전체 플랫폼](../README.ko.md)

[English](README.md) | [한국어](README.ko.md)

# macOS용 Skydive MCP

**실험 버전입니다. 실제 Mac의 Skydive에서 한 번도 실행해 보지 않았습니다.**
자동 테스트는 macOS 호출을 흉내 내어 코드의 동작만 확인합니다. 실제 Mac에서 Skydive를 열고, 글을 입력해 보내고, 화면을 캡처할 수 있는지는 [실제 Mac에서 확인할 항목](#실제-mac에서-확인할-항목)을 해 보기 전에는 알 수 없습니다.

비공식 프로젝트입니다. OpenAI와 관련이 없으며 공식 Skydive API를 사용하지 않습니다.

## 필요한 것

- Skydive를 실행할 수 있는 Mac. Skydive에 로그인되어 있고 화면이 영어로 표시되어야 합니다.
- 같은 Mac에 설치한 [uv](https://docs.astral.sh/uv/getting-started/installation/)와 Python 3.11 이상.
- 같은 Mac에서 실행하는 MCP 클라이언트(Claude Code 또는 Codex).

## 설치

1. macOS가 앱을 찾을 수 있도록 ChatGPT에서 Skydive를 한 번 열었다가 닫습니다.
2. 서버를 설치합니다.

   ```bash
   git clone https://github.com/jumoooo/skydive-mcp.git ~/skydive-mcp
   cd ~/skydive-mcp
   uv sync --locked
   ```

3. [codex-config.toml](codex-config.toml) 또는 [claude-config.json](claude-config.json)의 내용을 클라이언트 설정에 넣고 `YOUR_MAC_USER`를 자신의 사용자 이름으로 바꿉니다. 서버 파일은 저장소 루트의 `server.py`입니다.
4. 시스템 설정에서 Python을 실행하는 앱(터미널이나 클라이언트 앱)에 **손쉬운 사용**과 **화면 기록** 권한을 허용합니다. 키 입력을 보내는 권한은 손쉬운 사용에 포함됩니다. 목록에 앱이 없으면 + 버튼으로 추가합니다.
5. 클라이언트를 다시 시작하고 `skydive_status`를 호출해 달라고 요청합니다. 작업이 없으면 보조 프로그램이 `standby`로 표시되고 앱은 열리지 않습니다.

권한은 Skydive를 열기 전에 모두 확인합니다. 빠진 권한이 있으면 `accessibility_required`, `input_permission_required`, `screen_recording_required` 가운데 하나로 멈추고 아무것도 보내지 않습니다.

다른 Skydive 자동화 프로젝트와 동시에 실행하지 않습니다. 그 프로젝트는 다른 잠금을 쓰므로 이 서버가 작업을 예약했는지 알지 못합니다.

## 동작과 제한

도구 다섯 개와 실행, 관찰, 확인, 종료로 이어지는 순서는 Windows와 같습니다.

- 요청은 **한 줄, 최대 500 UTF-16 단위**입니다. 일부 이모지는 2단위로 셉니다.
- 요청은 한 번만 보냅니다. 입력하는 동안 포커스나 입력한 글이 바뀌면 Return을 누르지 않고 글을 그대로 둡니다.
- 입력을 마치면 Skydive가 대기 상태가 될 때까지 최대 10초 기다립니다. 그때까지 대기 상태가 되지 않으면 Return을 누르지 않습니다.
- Skydive가 이미 열려 있으면 `reuse_existing`이 true일 때만 작업을 받습니다. 이렇게 재사용한 Skydive는 작업이 끝나도 닫지 않습니다.
- Skydive가 열릴 때 음성이 켜질 수 있습니다. 서버는 자신이 연 Skydive에서만 글 입력으로 바꿉니다.
- 작업의 제한 시간은 30초에서 1,800초이며 기본값은 300초입니다. 클라이언트 연결이 끊겨도 보조 프로그램이 제한 시간을 지키고, 자신이 연 Skydive를 닫습니다. 보조 프로그램이 강제로 종료되거나 Mac이 꺼지면 다음에 보조 프로그램이 시작될 때 제한 시간을 적용합니다.
- 활성 작업이 없고 60초 동안 요청이 없으면 보조 프로그램은 종료됩니다. 보조 프로그램을 켜 둔 시간이 작업의 제한 시간을 줄이지 않습니다. Skydive 종료에 실패하면 보조 프로그램은 연결 가능한 상태를 유지하며 30초마다 종료를 다시 시도합니다.
- `skydive_run`은 가장 느린 경우 몇 분이 걸릴 수 있습니다. 그래서 Codex 설정 예시에 `tool_timeout_sec = 180`을 넣었습니다.

### 필요한 화면 이름

서버는 아래 영어 이름으로 화면 요소를 찾습니다. Skydive가 이름을 바꾸거나 다른 언어로 표시하면 작업이 오류로 멈춥니다.

| 위치 | 이름 |
|---|---|
| 창 제목 | `Skydive Launcher` |
| 입력란 설명 | `Instructions` |
| 메뉴 항목 | `Start Voice`, `Stop Voice`, `Show Composer`, `Hide Composer`, `Stop Skydive` |

## 화면 캡처

`skydive_observe`를 처음 호출하면 이미지 없이 창 목록만 돌려줍니다. 목록에 있는 `target`을 다음 호출의 `window`에 넣습니다.

| 모드 | 캡처하는 범위 |
|---|---|
| `window` | 선택한 창. 그림자는 빠집니다. 두 화면에 걸친 창은 거절합니다. |
| `region` | `left`, `top`, `width`, `height`로 정한 영역. 단위는 Retina 픽셀이 아니라 **macOS 화면 포인트**입니다. 음수 좌표도 쓸 수 있습니다. 영역은 한 화면 안에 있어야 합니다. |
| `monitor` | Skydive가 있는 화면 전체. `capture_mode=monitor`를 지정했을 때만 캡처합니다. Skydive 창이 정확히 하나 발견되어야 합니다. |

- 결과에는 `coordinate_space=macos_screen_points`, 캡처한 범위, 실제 이미지 크기인 `pixel_size`가 들어 있습니다.
- 이미지는 한 변이 최대 8,192픽셀, 전체가 최대 16,777,216픽셀입니다.
- 캡처하는 동안 창이 움직이거나 화면 배치가 바뀌면 이미지를 버립니다. 캡처에 실패해도 더 넓은 범위로 바꿔 찍지 않습니다.
- 창 목록에는 일반 층(window layer 0)의 창만 들어갑니다. Skydive가 입력 창을 다른 층에 떠 있는 패널로 그린다면 `monitor` 모드가 찾지 못합니다. 이 부분은 테스트하지 않았습니다. 찾지 못하면 `window`나 `region`을 씁니다.

## 상태 파일과 복구

기본 폴더는 `~/.local/state/skydive-mcp`입니다. 바꾸려면 모든 클라이언트의 `SKYDIVE_STATE_DIR`에 같은 절대 경로를 짧게 지정합니다. 폴더 권한은 0700이어야 합니다.

| 파일 | 내용 |
|---|---|
| `active.json` | 지금 진행 중인 작업 |
| `<task_id>.json` | 끝난 작업의 결과와 확인 근거 |
| `<task_id>-<id>.jpg` | 캡처한 이미지 |
| `operation.lock` | 클라이언트들이 함께 쓰는 잠금 |
| `mac-session.json` | 최근 Skydive 세션의 단계, 제한 시간, 종료 결과 |
| `mac-launch-<task_id>.attempt` | Skydive를 열기 직전에 남기는 기록 |
| `mac-launch-<task_id>.json` | 사용 중인 Skydive의 프로세스 ID, 시작 시각, 경로 |
| `mac-helper.lock`, `mac.sock` | 보조 프로그램의 잠금과 로컬 소켓 |

요청, 결과, 이미지는 자동으로 지우지 않습니다.

작업과 앱 시작 기록은 접근 권한을 제한한 임시 파일에 쓴 뒤 디스크에 동기화하고 교체합니다. 저장에 실패하면 다음 화면 조작 요청을 보내지 않습니다. 상태 폴더는 파일 잠금과 파일·디렉터리 동기화를 지원하는 로컬 파일시스템에 둡니다.

오류가 나면 `skydive_status`를 호출한 뒤 `skydive_finish`나 `skydive_cancel`로 끝냅니다. 같은 요청을 다시 보내지 않습니다. 결과의 `cleanup` 값으로 Skydive가 어떻게 되었는지 알 수 있습니다.

| `cleanup` | 의미 |
|---|---|
| `owned_process_exited` | 이 작업을 위해 연 Skydive가 종료되었습니다. |
| `borrowed_process_preserved` | 재사용한 Skydive를 열어 둔 채 끝냈습니다. |
| `no_launch_attempted` | Skydive를 열기 전에 작업이 실패했습니다. |
| `launch_unconfirmed` | Skydive를 열려고 했지만 열렸는지 확인하지 못했습니다. 닫은 앱과 보낸 요청은 없으며, Skydive가 아직 열려 있을 수 있습니다. Mac을 확인하고 필요하면 직접 닫습니다. |

작업을 위해 연 Skydive를 닫지 못하면 작업 예약이 그대로 남습니다. Skydive를 직접 닫고 `skydive_cancel`을 다시 호출합니다.

보조 프로그램을 시작하지 못했고 앱 실행 요청도 보내기 전이었다면, 취소할 때 보조 프로그램을 다시 켜지 않고 로컬 예약을 해제합니다(`cleanup.status=no_begin_attempted`). 보조 프로그램의 상태를 확인하지 못했다면 그 사실은 `helper_cleanup`에 별도로 남습니다. 앱 실행 응답이 유실됐거나 이 구분이 없는 이전 기록은 보조 프로그램을 통해 복구해야 합니다. 재시작할 때는 만료된 세션을 정리할 수 있도록 최대 15초 동안 보조 프로그램의 시작을 기다립니다.

## 실제 Mac에서 확인할 항목

Skydive에 로그인한 실제 Mac이 필요합니다. 아직 하나도 해 보지 않았습니다.

1. Skydive를 닫은 상태에서 `skydive_status`를 호출합니다. `standby`가 표시되고 앱은 열리지 않아야 합니다.
2. TextEdit 새 문서에 `MAC_SKYDIVE_OK`를 입력하고 다른 문서는 건드리지 말라고 요청합니다.
3. 대상을 정하지 않고 관찰해서 이미지가 없는지 확인합니다. 그다음 TextEdit 창을 선택해 이미지를 봅니다.
4. 글자가 정확한지 확인하고 작업을 끝냅니다. Skydive와 보조 프로그램은 종료되고 TextEdit 문서는 열려 있어야 합니다.
5. Retina 화면과 음수 좌표를 쓰는 두 번째 화면에서 작은 영역을 캡처합니다. 위치와 픽셀 크기를 확인합니다.
6. `monitor` 모드를 실행하고 Skydive 창을 찾는지 기록합니다.
7. 이미 열려 있고 대기 중인 Skydive를 재사용합니다. 작업을 끝낸 뒤에도 열려 있어야 합니다.
8. 제한 시간을 30초로 정해 작업을 실행하고 더 호출하지 않습니다. 작업을 위해 연 Skydive가 종료되어야 합니다.
9. 권한을 하나씩 끕니다. Skydive가 열리기 전에 해당 권한의 오류로 멈춰야 합니다.
10. 남아 있던 글, 입력 중의 키 누름, 포커스 변경, 응답 유실을 각각 만들어 봅니다. 같은 요청이 두 번 전송되지 않아야 합니다.
11. Skydive 열기를 실패하게 만든 뒤 취소합니다. 파일을 지우지 않고도 다음 작업을 시작할 수 있어야 합니다.

macOS 버전, Mac 모델, Skydive 버전, 권한을 허용한 앱, 직접 본 결과를 기록합니다.

## GitHub에서 실행하는 검사

[platform-checks.workflow.yml](platform-checks.workflow.yml)은 Linux와 macOS에서 테스트를 실행하는 GitHub Actions 템플릿입니다. 아직 켜지 않았고 실행한 적도 없습니다. 쓰려면 `.github/workflows/test.yml`로 복사합니다. macOS에서는 Apple 프레임워크도 불러오지만 Skydive를 열지는 않습니다.

## 참고 자료

- [gulbaki/skydive-mcp](https://github.com/gulbaki/skydive-mcp) (MIT): 화면 이름, 서명 확인, 시작 순서, 읽기 재시도, 전송 전 확인을 이 프로젝트에서 가져와 고쳤습니다. 라이선스 고지는 [THIRD_PARTY_NOTICES.md](THIRD_PARTY_NOTICES.md)에 있습니다.
- [Apple Accessibility API](https://developer.apple.com/documentation/applicationservices/axuielement)
- [Apple 창 목록 API](https://developer.apple.com/documentation/coregraphics/cgwindowlistcopywindowinfo(_:_:))
- [PyObjC ApplicationServices 설명](https://pyobjc.readthedocs.io/en/latest/apinotes/ApplicationServices.html)

[← 전체 플랫폼](../README.ko.md) · [English](README.md)

# Mac 연결 — 실험 버전

**실제 Mac의 Skydive에서 실행 검증하지 않았습니다.** 공통 로직 테스트,
Apple API 로드 검사, 실제 화면 조작은 서로 다른 검증 단계입니다.

## 설치

Skydive를 사용할 수 있는 Mac에 ChatGPT·Skydive, Python 3.11 이상, uv가 필요합니다.
Skydive는 영어 UI를 기준으로 구현했습니다. ChatGPT에서 한 번 열어 로그인하고 닫아 주세요.

```bash
git clone https://github.com/jumoooo/skydive-mcp.git ~/skydive-mcp
cd ~/skydive-mcp
uv sync --locked
```

기능 PR 병합 전에는 기본 브랜치에 Mac 코드가 없을 수 있으므로 테스트할 기능 브랜치를 선택합니다.
[Codex 예제](codex-config.toml) 또는 [Claude 예제](claude-config.json)의
`YOUR_MAC_USER`를 실제 사용자 이름으로 바꾸어 등록합니다. 실행 파일은 루트 `server.py`입니다.
Windows 환경 변수, PowerShell, 관리자 권한은 필요하지 않습니다.

macOS 시스템 설정에서 Python을 실행하는 앱의 **손쉬운 사용·입력 이벤트·화면 기록 권한**을
허용하고 클라이언트를 재시작합니다. 권한을 어느 앱에 부여해야 하는지는 macOS가 결정합니다.
이 프로젝트는 권한 설정을 직접 수정하거나 우회하지 않습니다.

`skydive_status`가 앱을 켜지 않고 `standby`를 반환하는지 먼저 확인합니다.
다른 Skydive 자동화 프로젝트는 별도의 잠금을 쓰므로 동시에 실행하지 마세요.

## 주요 차이

- 도구 5개와 `실행 → 관찰 → 검증 → 종료` 흐름은 Windows와 같습니다.
- 요청은 **한 줄, 최대 500 UTF-16 단위**입니다. 일부 이모지는 2단위로 셉니다.
- 요청은 한 번 자동 전송합니다. 입력·포커스·앱 식별이 불확실하면 멈춥니다.
- 기존 Skydive는 명시적으로 재사용할 때만 연결하며 종료하지 않습니다.
- 같은 사용자 권한의 보조 프로세스가 Unix socket으로 연결됩니다. MCP가 끊겨도
  제한 시간을 감시합니다. 네이티브 호출도 남은 제한 시간을 넘기지 않도록 합니다.
- Mac 시작 시 음성이 잠시 켜질 수 있습니다. 자신이 실행한 인스턴스만 입력 모드로 전환합니다.
- 실행 응답 유실에 대비해 앱 식별 기록을 남깁니다. 그 기록 전에 실행 결과가 불확실해지면
  자동으로 다른 앱을 종료하지 않고 미검증 상태로 보존합니다.

## 화면과 기록

기본 관찰은 창 목록만 반환합니다. 화면 기록 권한이 필요할 수 있습니다.
창 캡처는 그림자 없는 해당 창 이미지입니다. 여러 화면에 걸친 창은 캡처를 거절합니다.
영역 좌표는 **macOS 화면 포인트**이고, Retina 이미지의 실제 픽셀 크기는 별도로 반환합니다.
한 화면 안의 영역만 허용하며 실패 시 더 넓게 촬영하지 않습니다.

기본 기록 위치는 `~/.local/state/skydive-mcp`입니다. 요청·결과·이미지와 Mac 세션 식별
기록을 보관하며 자동 삭제하지 않습니다. 두 클라이언트는 같은 상태 경로를 사용해야 합니다.

## 실제 Mac에서 남은 검사

TextEdit 새 문서에 `MAC_SKYDIVE_OK` 입력 → 해당 창에서 글자 확인 → 종료를 검사해야 합니다.
이후 Retina·음수 좌표 캡처, 기존 세션 보존, 30초 시간 만료, 권한 누락,
초안·포커스 변화·응답 유실 시 중복 전송 방지까지 확인해야 합니다.

Linux Docker는 공통 로직만 검사할 수 있습니다. Mac CI에서 Apple API가 로드돼도
로그인된 Skydive의 실제 업무 성공을 증명하지 않습니다.
세부 절차는 [영문 실기 검증 항목](README.md#live-acceptance)에 있습니다.

Mac CI는 [템플릿](platform-checks.workflow.yml)으로 준비했습니다. 현재 GitHub 인증에
`workflow` 권한이 없어 활성화하지 않았습니다. 권한이 있는 인증으로
`.github/workflows/test.yml`에 복사한 뒤 실행 결과를 확인해야 합니다.

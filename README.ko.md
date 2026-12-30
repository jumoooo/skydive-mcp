[English](README.md) | [한국어](README.ko.md)

# Skydive MCP

Claude Code와 Codex가 필요할 때 Skydive를 켜고, 컴퓨터 조작을 맡기고,
화면·산출물을 확인한 뒤 종료하게 하는 로컬 MCP입니다.
공식 OpenAI API가 아닌 UI 자동화 연결입니다.

| 폴더 | 실행 환경 | 검증 상태 | 설치 |
|---|---|---|---|
| `win/` | Windows + WSL의 MCP 클라이언트 | 기존 Windows 실기 검증, 연결 로직 유지 | [Windows 안내](win/README.ko.md) |
| `mac/` | 같은 Mac의 MCP 클라이언트와 Skydive | **실험적 구현, 실제 Mac·Skydive 실행 미검증** | [Mac 안내](mac/README.ko.md) |

루트의 `server.py`는 5개 공통 MCP 도구, 작업 예약, 검증 근거, 종료 기록을 관리합니다.
`platform_bridge.py`가 운영체제에 맞는 `win/` 또는 `mac/` 연결을 선택합니다.
두 폴더는 전체 저장소와 함께 사용하며, 각각만 복사하는 독립 패키지는 아닙니다.

## 공통 사용 흐름

1. `skydive_run`: 실행하고 요청을 한 번 전달. 작업 ID 보관.
2. `skydive_observe`: 창 목록 조회 후 원하는 창·영역을 선택해 촬영.
3. Claude/Codex가 화면이나 생성 파일에서 실제 결과 확인.
4. `skydive_finish`: 확인 근거와 성공·실패·미검증 결과를 기록하고 종료.
5. 상태 복구는 `skydive_status`, 중단은 `skydive_cancel`.

전달 성공을 업무 완료로 간주하지 않습니다. 두 클라이언트는 같은 사용자와 상태
디렉터리에서 한 작업만 공유합니다. 불확실한 요청은 재전송하지 않으며,
명시적으로 빌려 쓰는 기존 Skydive는 종료하지 않습니다.
취소는 이미 수행한 변경을 되돌리거나 서버 측 취소를 증명하지 않습니다.

## Windows와 Mac의 차이

| 항목 | Windows / WSL | Mac 실험 버전 |
|---|---|---|
| 연결 | UI Automation, 관리자 Named Pipe helper | Accessibility·AppKit·Quartz, 일반 사용자 Unix socket helper |
| 권한 | Windows UAC | 손쉬운 사용·입력 이벤트·화면 기록 |
| 요청 | 최대 8,000자, 여러 줄 | 한 줄, 최대 500 UTF-16 단위 |
| 영역 좌표 | 물리 화면 픽셀 | macOS 화면 포인트, Retina 이미지 크기 별도 표시 |
| 창 캡처 | 보이는 클라이언트 영역, 겹친 창 포함 가능 | 선택한 창의 그림자 없는 캡처 |
| 여러 화면에 걸친 창 | 중심 모니터로 잘라 캡처 | 거절, 한 화면 안의 영역 지정 필요 |
| 제한 시간 | 기본 5분, 30초~30분 | 동일, 네이티브 호출도 남은 시간 안으로 제한 |

루트에서 `uv sync --locked`로 설치합니다. Mac 전용 의존성은 Mac에서만 설치됩니다.
Windows helper 배포 파일은 이제 `win/` 안에 있습니다. 기존 등록의 루트 `server.py`
경로는 유지할 수 있습니다. 상세 설치·권한·업데이트 절차는 플랫폼별 안내를 참고하세요.

## 검사 범위

```bash
uv run --locked python -m unittest discover -v -p 'test_*.py'
uv run --locked python test_bridge.py
```

자동 테스트는 중복 요청 차단, 종료·복구, 캡처 범위, 전송을 검사합니다.
Mac에서는 실제 Apple 프레임워크를 로드하고 키 이벤트를 만들되 전송하지 않는 검사도 합니다.
테스트를 실행해도 Skydive에 작업을 보내지 않습니다.
Linux Docker로는 공통 로직을 확인할 수 있지만 macOS GUI/API는 검증할 수 없습니다.
[CI 템플릿](mac/platform-checks.workflow.yml)은 아직 비활성 상태입니다. 워크플로를 쓸 수 있는
인증으로 `.github/workflows/test.yml`에 설치해야 합니다. CI 실행과 실기 검증은 별개입니다.

화면·요청·근거는 로컬에 남고 자동 삭제되지 않습니다. MCP 캡처 범위를 좁혀도
Skydive 자체의 화면 공유 범위까지 제한하는 것은 아닙니다.

## 출처

[MIT](LICENSE). Mac의 UI 식별 규칙과 입력·시작 정책은
[gulbaki/skydive-mcp](https://github.com/gulbaki/skydive-mcp)를 참고·변형했습니다.
원저작자의 MIT 고지는 [mac/THIRD_PARTY_NOTICES.md](mac/THIRD_PARTY_NOTICES.md)에 있습니다.

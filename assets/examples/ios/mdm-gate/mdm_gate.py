"""MDM 명령을 보내기 전에 서버가 거를 수 있는 조건을 계산한다 (iOS 기준).
- 명령별 조건은 Apple Device Management 문서의 'Command availability' 표에서 옮겼다(2026-12-23 확인).
- AccessRights 비트 뜻은 Apple의 MDM 페이로드 문서에서 옮겼다.
실제 허용 여부는 기기가 정한다. 이 표는 서버가 미리 막을 명령을 고르는 용도다.
실행: python3 mdm_gate.py
"""
import plistlib, uuid

RIGHTS = {   # 이름은 Apple 명령 문서의 'Required access right' 값. 문서에서 이름을 확인하지 못한 비트는 뜻만 적었다
    1: "AllowInspection",              # 설치된 구성 프로파일 조회
    2: "AllowInstallationRemoval",     # 구성 프로파일 설치·제거
    4: "AllowPasscodeRemovalAndLock",  # 잠금과 암호 제거
    8: "AllowDeviceErase",             # 초기화
    16: "기기 정보 조회(용량, 일련번호)",
    32: "네트워크 정보 조회(전화·SIM 번호, MAC)",
    64: "프로비저닝 프로파일 조회",
    128: "프로비저닝 프로파일 설치·제거",
    256: "AllowQueryApplications",     # 설치된 앱 조회
    512: "제한 관련 조회",
    1024: "AllowQuerySecurity",        # 보안 관련 조회
    2048: "AllowSettings",             # 설정 변경
    4096: "앱 관리",
}
BY_NAME = {v: k for k, v in RIGHTS.items()}

# 명령: (감독 필요, 사용자 등록 허용, 필요한 접근 권한)  ※ iOS 열만
COMMANDS = {
    "DeviceInformation":        (False, True,  None),   # 문서: Special Case (질의 항목에 따라 다름)
    "SecurityInfo":             (False, True,  "AllowQuerySecurity"),
    "ProfileList":              (False, True,  "AllowInspection"),
    "InstalledApplicationList": (False, True,  "AllowQueryApplications"),
    "Settings":                 (False, True,  "AllowSettings"),
    "DeclarativeManagement":    (False, True,  None),
    "DeviceLock":               (False, True,  "AllowPasscodeRemovalAndLock"),
    "ClearPasscode":            (False, False, "AllowPasscodeRemovalAndLock"),
    "EraseDevice":              (False, False, "AllowDeviceErase"),
    "EnableLostMode":           (True,  False, None),
    "DeviceLocation":           (True,  False, None),
    "RestartDevice":            (True,  False, "AllowPasscodeRemovalAndLock"),
    "ShutDownDevice":           (True,  False, "AllowPasscodeRemovalAndLock"),
    "DeviceConfigured":         (True,  False, None),
}

def check_access_rights(value):
    problems = []
    if value == 0:
        problems.append("0은 쓸 수 없다")
    if value & 2 and not value & 1:
        problems.append("2(프로파일 설치·제거)를 주면 1(조회)도 줘야 한다")
    if value & 128 and not value & 64:
        problems.append("128(프로비저닝 설치·제거)를 주면 64(조회)도 줘야 한다")
    return problems

def decode(value):
    return [name for bit, name in RIGHTS.items() if value & bit]

def can_send(cmd, device):
    supervised_needed, user_enrollment_ok, right = COMMANDS[cmd]
    if device["user_enrollment"] and not user_enrollment_ok:
        return "막음: 사용자 등록에서 허용 안 됨"
    if supervised_needed and not device["supervised"]:
        return "막음: 감독 필요"
    if right and not device["rights"] & BY_NAME[right]:
        return f"막음: {right} 권한 없음"
    return "보냄"

def build(cmd, **fields):
    body = {"Command": {"RequestType": cmd, **fields}, "CommandUUID": str(uuid.uuid4()).upper()}
    return plistlib.dumps(body)

devices = {
    "ADE 회사 iPad (감독, 8191)":       {"supervised": True,  "user_enrollment": False, "rights": 8191},
    "수동 등록 iPhone (비감독, 8191)":  {"supervised": False, "user_enrollment": False, "rights": 8191},
    "개인 iPhone 사용자 등록":           {"supervised": False, "user_enrollment": True,  "rights": 8191},
    "ADE 감독, 초기화·잠금 권한 뺌":      {"supervised": True,  "user_enrollment": False, "rights": 8191 & ~8 & ~4},
}

print("AccessRights 8191 =", len(decode(8191)), "개 권한 모두")
print("AccessRights 8179 =", ", ".join(n for n in RIGHTS.values() if n not in decode(8179)), "빠짐")
for v in (0, 2, 3, 128 | 1):
    print(f"AccessRights {v} 검사:", check_access_rights(v) or "문제 없음")

print()
names = list(devices)
print(f"{'명령':<26}" + "".join(f"| {n:<28}" for n in names))
for cmd in COMMANDS:
    print(f"{cmd:<26}" + "".join(f"| {can_send(cmd, devices[n]):<28}" for n in names))

print("\n--- 서버가 만든 DeviceLock 명령 plist ---")
print(build("DeviceLock", Message="회사 기기입니다", PhoneNumber="02-000-0000").decode())

# 기기 응답 처리: 같은 CommandUUID로 짝짓고 Status별로 나눈다
queue = {}
for cmd in ("DeviceInformation", "InstallApplication", "EraseDevice"):
    cid = str(uuid.uuid4()).upper()
    queue[cid] = {"cmd": cmd, "state": "보냄", "tries": 1}
cids = list(queue)
responses = [
    {"CommandUUID": cids[0], "Status": "Acknowledged", "QueryResponses": {"OSVersion": "26.1"}},
    {"CommandUUID": cids[1], "Status": "NotNow"},
    {"CommandUUID": cids[2], "Status": "Error",
     "ErrorChain": [{"ErrorDomain": "ExampleDomain", "ErrorCode": 1,
                     "LocalizedDescription": "(예시 오류)"}]},
    {"CommandUUID": "UNKNOWN-UUID", "Status": "Acknowledged"},
]
print("--- 응답 처리 ---")
for raw in (plistlib.dumps(r) for r in responses):
    r = plistlib.loads(raw)
    item = queue.get(r["CommandUUID"])
    if item is None:
        print(f"{r['CommandUUID']}: 대기열에 없는 UUID → 기록만 하고 무시")
        continue
    if r["Status"] == "Acknowledged":
        item["state"] = "완료"
    elif r["Status"] == "NotNow":
        item["state"] = "대기열에 남김(다음 Idle 때 다시)"
    elif r["Status"] == "Error":
        e = r["ErrorChain"][0]
        item["state"] = f"실패 기록 {e['ErrorDomain']} {e['ErrorCode']} (자동 반복 안 함)"
    print(f"{item['cmd']:<20} {r['Status']:<13} → {item['state']}")

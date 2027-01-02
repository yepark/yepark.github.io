"""python3 demo.py : 같은 정책을 세 형식으로 옮기고 스키마로 검사한 결과를 출력한다."""
import json

from policy_map import A_POLICY, A_PW, ANDROID, DDM, PROFILE, android_length_ignored, translate

print("스키마: Apple device-management release, Android Management API", ANDROID["version"], "revision", ANDROID["revision"])

print("\n== 1. 단위와 범위 (스키마에서 읽은 값)")
rows = [
    ("최소 길이", f"minLength {PROFILE['minLength']['range']}", f"MinimumLength {DDM['MinimumLength']['range']}",
     f"passwordMinimumLength {A_PW['passwordMinimumLength']['type']}/{A_PW['passwordMinimumLength']['format']}, 범위 표기 없음"),
    ("자동 잠금", f"maxInactivity {PROFILE['maxInactivity']['range']} 분", f"MaximumInactivityInMinutes {DDM['MaximumInactivityInMinutes']['range']} 분",
     f"maximumTimeToLock {A_POLICY['maximumTimeToLock']['type']}({A_POLICY['maximumTimeToLock']['format']}) 밀리초"),
]
for r in rows:
    print(" | ".join(r))

for name, pol in [("회사 정책 A", {"min_length": 8, "lock_minutes": 5, "camera": False, "alnum": True}),
                  ("회사 정책 B", {"min_length": 20, "lock_minutes": 30, "camera": False, "alnum": True})]:
    print(f"\n== 2. {name}: {pol}")
    out, warn = translate(pol)
    print(json.dumps(out, ensure_ascii=False))
    for w in warn:
        print("  경고:", w)

print("\n== 3. Android에서 최소 길이가 무시되는 quality")
for q in ("SOMETHING", "NUMERIC", "COMPLEXITY_HIGH", "BIOMETRIC_WEAK"):
    ignored, listed = android_length_ignored(q)
    print(f"  {q:<16} 길이 적용: {'아니오' if ignored else '예'}")
print("  (설명에 적용된다고 적힌 값:", ", ".join(listed) + ")")

print("\n== 4. '영숫자 암호'의 뜻이 두 Apple 스키마에서 다르다")
print("  프로파일 requireAlphanumeric:", PROFILE["requireAlphanumeric"]["content"].strip())
print("  DDM RequireAlphanumericPasscode:", DDM["RequireAlphanumericPasscode"]["content"].strip())

print("\n== 5. Android 카메라 필드 두 개")
print("  cameraAccess enum:", A_POLICY["cameraAccess"]["enum"])
print("  cameraDisabled deprecated:", A_POLICY["cameraDisabled"].get("deprecated"), "/", A_POLICY["cameraDisabled"]["description"][:95])

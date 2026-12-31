"""MDM 등록 프로파일(enrollment.mobileconfig)을 plistlib로 만든다. 서명하지 않는다.

  python3 build_profile.py            # enrollment.mobileconfig 생성

구성: 최상위 Configuration 페이로드 안에
  1) com.apple.security.scep : 기기 ID 인증서를 SCEP로 발급받는 페이로드
  2) com.apple.mdm           : IdentityCertificateUUID가 1)의 PayloadUUID를 가리킨다
URL, Topic, Challenge는 모두 example.com 기준의 가짜 값이다.
"""
from __future__ import annotations

import plistlib
from pathlib import Path

HERE = Path(__file__).resolve().parent

# 재현할 수 있도록 UUID를 고정한다(블로그 본문 예시와 같은 값).
PROFILE_UUID = "8A7B2C3D-0000-4000-8000-000000000001"
SCEP_UUID = "8A7B2C3D-0000-4000-8000-000000000002"
MDM_UUID = "8A7B2C3D-0000-4000-8000-000000000003"


def build() -> dict:
    scep = {
        "PayloadType": "com.apple.security.scep",
        "PayloadVersion": 1,
        "PayloadIdentifier": "com.example.mdm.enroll.scep",
        "PayloadUUID": SCEP_UUID,
        "PayloadDisplayName": "기기 ID 인증서",
        "PayloadContent": {
            "URL": "https://mdm.example.com/scep",
            "Name": "example-mdm-ca",
            "Challenge": "dummy-one-time-challenge",
            "Subject": [[["O", "Example Corp"]], [["CN", "device-identity"]]],
            "Keysize": 2048,
            "Key Type": "RSA",
            "Key Usage": 5,
        },
    }
    mdm = {
        "PayloadType": "com.apple.mdm",
        "PayloadVersion": 1,
        "PayloadIdentifier": "com.example.mdm.enroll.mdm",
        "PayloadUUID": MDM_UUID,
        "ServerURL": "https://mdm.example.com/mdm/connect",
        "CheckInURL": "https://mdm.example.com/mdm/checkin",
        "Topic": "com.apple.mgmt.External.00000000-0000-0000-0000-000000000000",
        "IdentityCertificateUUID": SCEP_UUID,
        "AccessRights": 8191,
        "CheckOutWhenRemoved": True,
        "SignMessage": True,
    }
    return {
        "PayloadType": "Configuration",
        "PayloadVersion": 1,
        "PayloadIdentifier": "com.example.mdm.enroll",
        "PayloadUUID": PROFILE_UUID,
        "PayloadDisplayName": "Example MDM 등록",
        "PayloadOrganization": "Example Corp",
        "PayloadContent": [scep, mdm],
    }


def main() -> None:
    out = HERE / "enrollment.mobileconfig"
    out.write_bytes(plistlib.dumps(build(), fmt=plistlib.FMT_XML, sort_keys=False))
    print(f"작성: {out.name} ({out.stat().st_size} bytes, 서명 안 함)")


if __name__ == "__main__":
    main()

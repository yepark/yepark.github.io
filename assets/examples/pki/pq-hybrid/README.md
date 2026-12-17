# 하이브리드와 단독 양자 내성 암호 실습

Python 3.13.18 / cryptography 50.0.1에서 2026-12-17 실행했다.

```bash
python3 -m venv .venv
.venv/bin/python -m pip install -r requirements.txt
.venv/bin/python pq_hybrid_demo.py
```

하는 일:

1. X25519와 ML-KEM-768로 TLS 1.3 X25519MLKEM768과 같은 배치의 key_share를 만들고 공유 비밀을 연결한다 (ML-KEM 먼저).
2. 연결한 공유 비밀과 트랜스크립트 해시로 HKDF-SHA256 키를 유도하고 AES-GCM으로 암호화한다.
3. 한쪽 공유 비밀만 아는 공격자를 가정해 복호화가 실패하는지 본다 (증명이 아닌 직관용 실험).
4. XOR 결합과 연결 후 HKDF 결합을 비교한다.
5. X25519 단독, ML-KEM-768 단독, 하이브리드의 전송 크기를 잰다.
6. 교환 한 번에 드는 시간을 잰다 (기계마다, 실행마다 다르다).
7. Ed25519와 ML-DSA-65 이중 서명을 만들고 둘 다 통과해야 유효한지 확인한다.

주의:

- 실제 TLS 핸드셰이크나 TLS 1.3 키 일정을 구현하지 않는다. 라벨 `yep-demo pq-hybrid v1`은 이 예제 전용이다.
- 7번의 이중 서명은 RFC 10073(Composite ML-DSA)의 형식이 아니다. 실제 시스템에는 표준 형식을 구현한 라이브러리를 쓴다.
- 키는 매번 새로 만들고 파일에 저장하거나 출력하지 않는다. 키 앞 8바이트만 비교용으로 출력한다. 외부 서비스에 요청하지 않는다.

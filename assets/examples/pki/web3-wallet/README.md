# Web3 지갑 키와 서명 오프라인 예제

글: https://yepark.github.io/pki/web3-wallet/

BIP-39 니모닉에서 시드, BIP-32/44 경로로 이더리움 주소를 직접 유도하고, EIP-191·EIP-712·트랜잭션 서명과 Sign-In with Ethereum(EIP-4361) 검증을 실행한다.

## 실행

```sh
python3 -m venv .venv
. .venv/bin/activate
python3 -m pip install -r requirements.txt
python3 wallet_demo.py
```

Python 3.13.18, eth-account 0.13.7(eth-keys 0.8.0, eth-utils 6.0.0, eth-abi 6.0.0, pycryptodome 3.24.1 포함)에서 확인했다.

## 주의

- 네트워크에 연결하지 않는다. RPC 호출도, 트랜잭션 전송도 하지 않는다.
- `abandon ... about` 니모닉은 BIP-39 공개 테스트 벡터다. 이 니모닉의 주소와 개인 키는 누구나 계산할 수 있다. 여기에 자산을 넣으면 바로 잃는다.
- 실제 지갑의 니모닉이나 개인 키를 이 스크립트에 넣지 않는다.
- SIWE 검증기는 학습용으로 필수 필드만 다룬다. 실제 서비스는 규격의 ABNF 전체, ERC-1271 컨트랙트 계정 검증, nonce 저장소의 만료 처리가 필요하다.

## 출력에서 볼 것

1. 니모닉 체크섬과 PBKDF2 시드가 BIP-39 테스트 벡터와 같다.
2. 직접 구현한 BIP-32가 BIP-32 테스트 벡터 1과 같다.
3. `m/44'/60'/0'/0/0` 주소가 eth-account 문서의 예제, eth-account 자체 구현과 같다.
4. EIP-55 체크섬은 한 글자 대소문자만 바꿔도 실패한다.
5. 일반(비강화) 자식 개인 키 하나와 부모 xpub이 새면 부모 개인 키가 복원된다.
6. EIP-191 서명은 메시지가 한 글자만 달라도 다른 주소로 복원된다.
7. s를 n-s로 바꾼 서명도 복원은 된다. low-s 검사는 검증자가 따로 해야 한다.
8. 트랜잭션은 chainId가 서명 대상에 들어간다.
9. EIP-712는 chainId, verifyingContract, name이 다르면 다른 주소로 복원된다. 같은 도메인 안의 재사용은 nonce로 막는다.
10. SIWE 서버는 도메인, nonce, 만료, 주소 형식, 서명자를 차례로 검사한다.

---
title: "Web3의 실행 경계: 로컬 EVM에서 배포·호출·실패 확인하기"
description: "로컬 EVM에 Solidity 에스크로를 배포하고 ethers로 읽기와 쓰기를 실행합니다. 권한·중복 지급·수신자 거부를 검증하며 revert, 가스, 확정성과 애플리케이션 신뢰 경계를 구분합니다."
parent: "보안"
study_group: identity
nav_order: 22
permalink: /pki/web3/
last_modified_at: 2026-12-04
seo:
  type: BlogPosting
date: 2026-11-25
first_written: 2026-11-25
last_modified_date: 2026-12-04
tags: [PKI, Web3, 블록체인, 스마트컨트랙트, DeFi, NFT, Ethereum]
---

# Web3의 실행 경계: 로컬 EVM에서 배포·호출·실패 확인하기
{: .no_toc }

<!-- NotebookLM 듣기 링크: yep 요청으로 유지한다. 지우지 않는다. -->
<p class="article-listen"><a href="https://notebook.google.com/notebook/1d6cad10-b6a1-47bc-9101-d7bbcf55cff6/artifact/e7f953e9-5a87-49f6-858e-841432d5afea" target="_blank" rel="noopener">NotebookLM에서 대화로 듣기</a> <span>약 21분 · AI가 만든 오디오 · 비공개라 아직 열 수 없음</span></p>

{% include article-toc.md %}

지갑에서 트랜잭션 전송 버튼을 눌렀다고 서비스 처리가 끝난 것은 아니다. 서명, 네트워크 전파, 블록 포함, 컨트랙트 실행 성공과 애플리케이션 상태 반영은 각각 확인해야 할 단계다.

Web3는 하나의 확정된 표준이 아니다. 여기서는 지갑과 블록체인 컨트랙트를 사용하는 애플리케이션을 대상으로, **누가 어떤 상태를 바꾸고 무엇을 신뢰해야 하는지** 살펴본다. 실제 자금이나 지갑 없이 로컬 EVM에서 배포·읽기·쓰기·실패를 실행한다.

## 서버가 사라지는 대신 신뢰 경계가 이동한다

일반 웹 서비스에서 서버가 DB 상태를 바꾸듯, 컨트랙트 기반 서비스에서는 트랜잭션 실행이 체인 상태를 바꾼다. 브라우저 UI, RPC 제공자와 인덱싱 서버는 별도로 남을 수 있다.

```text
사용자 입력
  → 프론트엔드가 호출 대상·인수를 구성
  → 지갑이 사용자에게 서명을 요청
  → RPC를 통해 트랜잭션 전파
  → 체인의 규칙에 따라 실행·기록
  → 영수증과 상태를 조회해 UI 갱신
```

블록체인을 쓴다고 모든 데이터가 사용자 소유가 되거나 서비스 중단이 없어지는 것은 아니다. UI·RPC·외부 저장소의 가용성, 관리 키와 업그레이드 권한도 사용자 경험에 영향을 준다. 거래 이력의 공개 여부와 개인정보 보호는 별도의 설계 문제다.

컨트랙트에는 상태와 실행 코드가 있다. 실행은 트랜잭션의 입력과 그 블록의 문맥에 따라 결정된다. 일반 서버처럼 외부 HTTP API를 직접 호출할 수는 없다. 블록 시각 같은 문맥 값은 있지만, 이를 정확한 외부 시계나 예측할 수 없는 난수와 동일하게 취급하면 안 된다.

## 실습 환경을 고정한다

[전체 소스 다운로드](/assets/examples/pki/web3-local.zip)를 풀고 `web3-local` 폴더에서 실행한다.

```bash
npm ci --ignore-scripts --no-audit --no-fund
npm test
```

실행 환경은 Node.js 26.4.0, npm 11.17.0, Solidity 컴파일러 `solc-js` 0.8.39, ethers 6.17.0, Ganache 7.9.2다. 2026년 12월 3일 확인했고 버전 잠금 파일을 포함했다.

로컬 체인은 메모리에 만들고 테스트 뒤 닫는다. 외부 RPC, MetaMask, 계정 키, API 키나 실제 자금은 필요 없다. 처음 의존성을 설치할 때는 npm 레지스트리 연결이 필요하다.

컴파일 대상 EVM과 로컬 체인의 하드포크는 **Shanghai**로 맞췄다. 최신 컴파일러의 기본 출력이 로컬 실행기의 지원 명령보다 앞서면 논리 오류와 무관한 실행 실패가 날 수 있어 호환 범위를 고정했다. 현재 메인넷을 재현하는 설정은 아니다.

{: .note }
Node.js 26에서는 Ganache의 네이티브 bigint·µWS 모듈 호환 경고와 JavaScript 구현으로 전환하는 안내가 나왔다. 그 경로에서 아래 기능 검사를 통과했다. 성능이나 처리량은 측정하지 않았다.

## 구매자만 한 번 지급할 수 있게 만든다

`Escrow.sol`은 배포할 때 받은 값을 보관한다. 구매자와 판매자, 예치액은 생성자에서 정하며 이 예제에서는 변경할 수 없다. 구매자만 `release`를 호출하고, 같은 예치를 두 번 지급하지 못하게 한다.

다음은 실행한 컨트랙트의 핵심 부분이다. 오류 선언과 생성자를 포함한 전체 파일은 내려받은 소스에 있다.

```solidity
function release() external {
    if (msg.sender != buyer) revert Unauthorized();
    if (released) revert AlreadyReleased();
    released = true;
    (bool sent, ) = seller.call{value: amount}("");
    if (!sent) revert TransferFailed();
}
```

호출자는 `msg.sender`로 확인한다. 프론트엔드에서 버튼을 숨기는 것은 이 검사를 대신하지 않는다. 누구나 계약 주소와 ABI를 알면 직접 호출을 시도할 수 있기 때문이다.

처리 순서는 조건 검사, 상태 변경, 외부 호출이다. 판매자가 컨트랙트라면 지급 중 그 코드가 실행될 수 있다. 외부 호출 전에 처리 상태를 바꾸는 것은 Checks–Effects–Interactions의 한 적용이다. 이것만으로 임의의 컨트랙트가 보안 감사를 통과한다는 뜻은 아니다.

`transfer` 대신 `call`을 쓰며 반환된 성공 여부를 검사했다. 지급이 실패하면 `TransferFailed`로 전체 호출을 되돌린다. 반대로 실패를 무시한 채 성공으로 응답하면 예치금이 남았는데 `released`만 참이 되는 상태를 만들 수 있다.

`release()`가 따라가는 순서는 이렇다.

1. **호출자가 구매자인가?** `msg.sender`로 확인한다
   - 아니오: `Unauthorized`로 되돌린다
   - 예: 다음 단계로
2. **아직 지급하지 않았나?**
   - 아니오: `AlreadyReleased`로 되돌린다
   - 예: 다음 단계로
3. **상태 변경** 외부 호출 전에 `released`를 참으로 바꾼다
4. **판매자에게 지급이 성공했나?** `call`이 반환한 성공 여부를 검사한다
   - 실패: `TransferFailed`로 전체 호출을 되돌린다
   - 성공: 다음 단계로
5. **완료** 예치금이 판매자에게 전달된다
{: .logic-flow data-title="Escrow.release가 지급을 처리하는 흐름"}

## 소스·ABI·실행 바이트코드를 연결한다

`study.mjs`는 로컬 Solidity 컴파일러에 소스를 넘기고 ABI와 배포 바이트코드를 얻는다. ABI는 함수 이름·인수·반환값·오류를 인코딩하거나 디코딩하는 인터페이스 정보다. ABI 자체가 코드의 안전성이나 배포 주소의 정체를 보증하지 않는다.

컴파일러의 error 심각도 메시지가 있으면 실행을 멈춘다. 이후 `ContractFactory`를 구매자 signer에 연결하고 판매자 주소와 예치액을 넘겨 배포한다. 소스의 `deploy` 함수가 이 작업과 배포 확인을 수행한다.

```javascript
const escrow = await deploy("Escrow", [await seller.getAddress()], amount);
const address = await escrow.getAddress();
assert.equal(await escrow.buyer(), await buyer.getAddress());
assert.equal(await escrow.amount(), amount);
assert.equal(await provider.getBalance(address), amount);
```

예제 주소는 실행 중 실제 배포 결과에서 얻는다. `0xAbc123...` 같은 자리표시자 주소를 복사해 바꾸는 단계가 없다. 로컬 계정은 실행마다 새로 만들어지므로 주소와 트랜잭션 해시는 고정 출력으로 비교하지 않는다.

## 읽기 호출과 트랜잭션을 구분한다

`amount()` 같은 읽기는 `eth_call`로 노드에서 실행을 시뮬레이션하고 결과를 돌려받는다. 이번 테스트는 읽기 전후 구매자의 트랜잭션 nonce가 같은지 확인했다. 읽기가 체인에 새 트랜잭션을 만드는 것은 아니다.

반면 `release()`는 signer를 통해 트랜잭션을 보낸다. 응답에서 해시를 얻는 것과 실행 성공을 확인하는 것은 다른 단계다.

```javascript
const transaction = await escrow.release();
const receipt = await transaction.wait();
assert.equal(receipt.status, 1);
assert.equal(await escrow.released(), true);
assert.equal(await provider.getBalance(address), 0n);
```

영수증을 받은 뒤 상태와 잔액을 다시 읽어, 예치금이 사라지고 판매자에게 정확히 전달됐는지 확인했다. 실제 체인에서는 블록 포함 후 재구성 가능성과 최종 확정 정책도 따로 고려한다. `wait()` 기본 호출 한 번이 모든 네트워크에서 최종 확정을 보증하는 것은 아니다.

읽기에 체인 트랜잭션 수수료가 들지 않는다는 것과 RPC 서비스를 무제한 무료로 쓴다는 것도 다르다. RPC 제공자의 사용량 제한·과금은 서비스 정책이다.

## 실패한 호출은 어디까지 되돌아가는가

테스트는 세 종류의 실패를 구분한다.

| 실패 | 만드는 조건 | 확인한 결과 |
| --- | --- | --- |
| 권한 없음 | 다른 로컬 계정이 호출 | `Unauthorized`, 예치금·상태 유지 |
| 중복 지급 | 정상 지급 뒤 구매자가 재호출 | `AlreadyReleased` |
| 수신자 거부 | 값을 받으면 revert하는 판매자 컨트랙트 | `TransferFailed`, 예치금·상태 복구 |
{: .compare}

처음에는 `staticCall()`로 실행을 시뮬레이션하고 ABI로 사용자 정의 오류를 해석한다. 그 후 수신자 거부 사례는 실제 로컬 트랜잭션으로도 보냈다. 명시적인 gas limit을 넣어 사전 가스 추정 단계에서 중단되지 않게 하고, 채굴된 실패 영수증의 `status=0`을 확인했다.

실행 로그에서 네이티브 모듈 안내를 제외한 결과다.

```text
PASS deploy: amount=1 ETH, released=false
PASS read: eth_call does not create a transaction
PASS simulated revert: Unauthorized
PASS write: status=1, released=true, seller received 1 ETH
PASS simulated revert: AlreadyReleased
PASS simulated revert: TransferFailed
PASS mined revert: status=0, released=false, deposit preserved, nonce consumed, fee paid
ALL LOCAL EVM CHECKS PASSED
```

수신자가 거부한 경우 앞서 쓴 `released=true`도 복구되어 거짓이었다. 지급 금액은 컨트랙트에 남았다. 하지만 실패한 트랜잭션을 보낸 계정의 nonce는 증가했고 수수료도 소비했다. “revert되면 아무 일도 없고 비용도 없다”고 처리하면 재시도·정산 UI를 잘못 만들 수 있다.

이 검증은 로컬 실행의 상태 변경과 실패 의미를 확인한 것이다. 공개 네트워크의 합의, 지갑 UI, 재구성, 최종 확정과 보안 감사를 검증하지 않았다.

## 지갑 서명과 서비스 로그인을 나눈다

지갑 연결은 앱이 계정 주소를 알게 되는 과정일 수 있다. 그것만으로 계정이 서명한 로그인 요청을 검증한 것은 아니다. Sign-In with Ethereum(ERC-4361)은 도메인, 체인 ID, nonce와 시각 등의 의미를 포함하는 메시지 형식을 정한다. 서비스는 이 문맥과 서명을 검증하고 재사용을 막은 뒤 자체 세션을 발급해야 한다.

개인 키 계정과 컨트랙트 계정의 검증 방식도 같지 않다. 컨트랙트 계정에는 ERC-1271 같은 규칙이 사용될 수 있다. 이번 에스크로 예제는 SIWE·컨트랙트 지갑 로그인이나 DID를 구현하지 않는다. 지갑 주소를 알았다는 이유로 그 주소가 특정 실명이나 DID라고 간주하지 않는다.

## 응용 이름보다 추가되는 규칙을 본다

| 응용 | 컨트랙트 외에 검토할 것 |
| --- | --- |
| DeFi | 담보·가격 입력·청산·관리 권한과 경제적 위험 |
| NFT | 토큰 소유권과 외부 파일·메타데이터·이용 권리의 구분 |
| DApp | UI·RPC·인덱서·외부 저장소와 체인 상태의 동기화 |
| 레이어 2 | 실행·데이터 가용성·증명·출금과 최종 확정의 조건 |
{: .compare}

NFT의 `ownerOf`로 확인한 토큰 소유와 연결된 이미지 파일의 영속성은 별개다. 토큰 기록만으로 저작권이나 파일 보존이 자동으로 생기지 않는다.

Optimistic 방식의 이의 제기와 validity proof 기반 방식의 검증 조건도 다르다. 증명이 있다는 이유로 모든 운영 단계가 즉시 최종 확정되는 것은 아니다. 구현과 데이터 게시, 정산 체인의 규칙을 확인해야 한다. 구체적인 실험 환경 없이 처리 속도 배수나 수수료 우위를 일반화하지 않는다.

배포된 실행 바이트코드와 사람이 읽는 소스 공개도 구분한다. 프록시·관리 기능이 있는 구성에서는 같은 서비스 주소가 실행하는 로직이나 설정이 바뀔 수 있다. “한 번 배포하면 어떤 방식으로도 변경할 수 없다”는 전제로 권한·업그레이드 위험을 생략하면 안 된다.

## 이 예제를 제품 에스크로로 사용하지 않는 이유

이 코드는 취소·기한·분쟁 해결·구매자 부재·키 분실을 처리하지 않는다. 구매자가 지급하지 않으면 예치금이 남는다. 블록체인 코드가 현실의 배송 완료 여부를 직접 아는 것도 아니다. 누가 완료를 판단하고 어떤 증거를 사용할지가 별도의 신뢰 조건이다.

단일 운영자를 신뢰할 수 있고 상태 변경을 그 운영자가 책임지는 요구라면 DB 트랜잭션·권한 검사·감사 로그와 비교한다. 여러 참여자가 독립적으로 동일한 상태 전이와 기록을 검증해야 하는 요구라면 컨트랙트, 합의와 외부 시스템의 비용까지 포함해 판단한다.

## 정리

컨트랙트 기반 앱은 서명과 실행, 영수증과 확정, 온체인 상태와 외부 서비스를 연결해야 한다. 로컬 예제에서 성공·권한 오류·중복 처리·지급 실패를 분리해 검증하면 UI의 “성공” 표시와 재시도 정책을 어떤 근거에 연결할지 구체적으로 판단할 수 있다.

다음에는 [DID](/pki/did/)에서 식별자와 문서, 검증 가능한 자격 증명의 신뢰 관계를 이어 읽는다.

## 참고

- [Solidity 보안 고려 사항과 Checks–Effects–Interactions](https://docs.soliditylang.org/en/v0.8.39/security-considerations.html)
- [ethers 6.17 컨트랙트 API](https://docs.ethers.org/v6/api/contract/)
- [Ethereum 트랜잭션](https://ethereum.org/developers/docs/transactions/)
- [Ethereum JSON-RPC의 eth_call](https://ethereum.org/developers/docs/apis/json-rpc/#eth_call)
- [ERC-4361: Sign-In with Ethereum](https://eips.ethereum.org/EIPS/eip-4361)
- [ERC-1271: 컨트랙트 서명 검증](https://eips.ethereum.org/EIPS/eip-1271)
- [Ethereum 레이어 2 문서](https://ethereum.org/layer-2/)
- [ERC-721: 토큰 소유와 메타데이터 인터페이스](https://eips.ethereum.org/EIPS/eip-721)

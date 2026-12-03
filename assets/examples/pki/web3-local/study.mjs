import assert from "node:assert/strict";
import { readFile } from "node:fs/promises";
import ganache from "ganache";
import solc from "solc";
import { BrowserProvider, ContractFactory, parseEther } from "ethers";

const input = {
    language: "Solidity",
    sources: { "Escrow.sol": { content: await readFile(new URL("./Escrow.sol", import.meta.url), "utf8") } },
    settings: {
        evmVersion: "shanghai",
        outputSelection: { "*": { "*": ["abi", "evm.bytecode.object"] } }
    }
};
const output = JSON.parse(solc.compile(JSON.stringify(input)));
const errors = (output.errors ?? []).filter(error => error.severity === "error");
assert.deepEqual(errors, [], "Solidity compilation must succeed");

const transport = ganache.provider({
    chain: { chainId: 1337, hardfork: "shanghai" },
    wallet: { totalAccounts: 3 },
    logging: { quiet: true }
});
const provider = new BrowserProvider(transport, undefined, { cacheTimeout: -1 });
const buyer = await provider.getSigner(0);
const seller = await provider.getSigner(1);
const outsider = await provider.getSigner(2);

async function deploy(name, args = [], value = 0n) {
    const artifact = output.contracts["Escrow.sol"][name];
    const factory = new ContractFactory(artifact.abi, artifact.evm.bytecode.object, buyer);
    const contract = await factory.deploy(...args, { value });
    await contract.waitForDeployment();
    return contract;
}

async function expectCallError(contract, signer, name) {
    await assert.rejects(
        contract.connect(signer).release.staticCall(),
        error => {
            assert.equal(error.code, "CALL_EXCEPTION");
            assert.equal(contract.interface.parseError(error.data).name, name);
            return true;
        }
    );
    console.log(`PASS simulated revert: ${name}`);
}

try {
    const amount = parseEther("1");
    const escrow = await deploy("Escrow", [await seller.getAddress()], amount);
    const address = await escrow.getAddress();
    assert.equal(await escrow.buyer(), await buyer.getAddress());
    assert.equal(await escrow.amount(), amount);
    assert.equal(await provider.getBalance(address), amount);
    assert.equal(await escrow.released(), false);
    console.log("PASS deploy: amount=1 ETH, released=false");

    const beforeRead = await provider.getTransactionCount(await buyer.getAddress());
    await escrow.amount();
    assert.equal(await provider.getTransactionCount(await buyer.getAddress()), beforeRead);
    console.log("PASS read: eth_call does not create a transaction");

    await expectCallError(escrow, outsider, "Unauthorized");
    assert.equal(await escrow.released(), false);
    assert.equal(await provider.getBalance(address), amount);

    const sellerBefore = await provider.getBalance(await seller.getAddress());
    const transaction = await escrow.release();
    const receipt = await transaction.wait();
    assert.equal(receipt.status, 1);
    assert.equal(await escrow.released(), true);
    assert.equal(await provider.getBalance(address), 0n);
    assert.equal(await provider.getBalance(await seller.getAddress()), sellerBefore + amount);
    console.log("PASS write: status=1, released=true, seller received 1 ETH");
    await expectCallError(escrow, buyer, "AlreadyReleased");

    const receiver = await deploy("RejectingSeller");
    const failedEscrow = await deploy("Escrow", [await receiver.getAddress()], amount);
    await expectCallError(failedEscrow, buyer, "TransferFailed");
    const nonceBeforeFailure = await provider.getTransactionCount(await buyer.getAddress());
    const balanceBeforeFailure = await provider.getBalance(await buyer.getAddress());
    const failedTransaction = await failedEscrow.release({ gasLimit: 150000n });
    await assert.rejects(failedTransaction.wait(), error => {
        assert.equal(error.receipt.status, 0);
        return true;
    });
    assert.equal(await failedEscrow.released(), false);
    assert.equal(await provider.getBalance(await failedEscrow.getAddress()), amount);
    assert.equal(await provider.getTransactionCount(await buyer.getAddress()), nonceBeforeFailure + 1);
    assert.ok(await provider.getBalance(await buyer.getAddress()) < balanceBeforeFailure);
    console.log("PASS mined revert: status=0, released=false, deposit preserved, nonce consumed, fee paid");
    console.log(`Compiler: ${solc.version()}`);
    console.log("ALL LOCAL EVM CHECKS PASSED");
} finally {
    await provider.destroy();
    await transport.disconnect();
}

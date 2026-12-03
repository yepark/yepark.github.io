// SPDX-License-Identifier: MIT
pragma solidity 0.8.39;

contract Escrow {
    address public immutable buyer;
    address payable public immutable seller;
    uint256 public immutable amount;
    bool public released;

    error Unauthorized();
    error AlreadyReleased();
    error InvalidDeposit();
    error TransferFailed();

    constructor(address payable recipient) payable {
        if (recipient == address(0) || msg.value == 0) revert InvalidDeposit();
        buyer = msg.sender;
        seller = recipient;
        amount = msg.value;
    }

    function release() external {
        if (msg.sender != buyer) revert Unauthorized();
        if (released) revert AlreadyReleased();
        released = true;
        (bool sent, ) = seller.call{value: amount}("");
        if (!sent) revert TransferFailed();
    }
}

contract RejectingSeller {
    receive() external payable {
        revert("reject payment");
    }
}

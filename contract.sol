// SPDX-License-Identifier: MIT
pragma solidity ^0.8.0;

contract MedicalLog {
    string public data;

    function storeData(string memory _data) public {
        data = _data;
    }

    function getData() public view returns (string memory) {
        return data;
    }
}
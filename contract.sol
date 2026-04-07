// SPDX-License-Identifier: MIT
pragma solidity ^0.8.0;

contract MedicalLog {

    struct Record {
        string patient;
        string disease;
        uint timestamp;
    }

    Record[] public records;

    function addRecord(string memory _patient, string memory _disease) public {
        records.push(Record(_patient, _disease, block.timestamp));
    }

    function getRecord(uint index) public view returns (string memory, string memory, uint) {
        Record memory r = records[index];
        return (r.patient, r.disease, r.timestamp);
    }

    function getCount() public view returns (uint) {
        return records.length;
    }
}
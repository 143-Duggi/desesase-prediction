# 🔗 Blockchain Deployment Guide - Hospital Management System

## Overview
This guide walks you through deploying the smart contract and configuring the blockchain integration for the Hospital Management System's hybrid logging.

## 📋 Prerequisites
- Metamask wallet installed
- Access to Polygon Amoy testnet
- MATIC tokens for gas fees (get from [Polygon Faucet](https://faucet.polygon.technology/))

## 🚀 Step 1: Deploy Smart Contract

### 1.1 Open Remix IDE
Go to [Remix IDE](https://remix.ethereum.org/)

### 1.2 Create the Contract File
1. Create a new file: `HospitalLogStorage.sol`
2. Copy the contract code from: `/home/amadeus/Projects/hospitalmanagement/hospital/contracts/HospitalLogStorage.sol`

### 1.3 Contract Code
```solidity
// SPDX-License-Identifier: MIT
pragma solidity ^0.8.19;

contract HospitalLogStorage {
    address public owner;
    uint256 public logCount;
    
    struct LogEntry {
        string merkleRoot;
        uint256 timestamp;
        address submitter;
        bool verified;
    }
    
    mapping(uint256 => LogEntry) public logs;
    mapping(string => bool) public merkleRootExists;
    
    event LogHashSubmitted(uint256 indexed logId, string merkleRoot, address indexed submitter);
    event LogVerified(uint256 indexed logId, string merkleRoot);
    
    modifier onlyOwner() {
        require(msg.sender == owner, "Only owner can call this function");
        _;
    }
    
    modifier onlyAuthorized() {
        require(msg.sender == owner, "Only authorized addresses can submit logs");
        _;
    }
    
    constructor() {
        owner = msg.sender;
        logCount = 0;
    }
    
    function submitLogHash(string memory _merkleRoot) public onlyAuthorized returns (uint256) {
        require(bytes(_merkleRoot).length > 0, "Merkle root cannot be empty");
        require(!merkleRootExists[_merkleRoot], "Merkle root already exists");
        
        logCount++;
        
        logs[logCount] = LogEntry({
            merkleRoot: _merkleRoot,
            timestamp: block.timestamp,
            submitter: msg.sender,
            verified: false
        });
        
        merkleRootExists[_merkleRoot] = true;
        
        emit LogHashSubmitted(logCount, _merkleRoot, msg.sender);
        
        return logCount;
    }
    
    function verifyLog(uint256 _logId) public onlyOwner {
        require(_logId > 0 && _logId <= logCount, "Invalid log ID");
        require(!logs[_logId].verified, "Log already verified");
        
        logs[_logId].verified = true;
        
        emit LogVerified(_logId, logs[_logId].merkleRoot);
    }
    
    function getLogEntry(uint256 _logId) public view returns (
        string memory merkleRoot,
        uint256 timestamp,
        address submitter,
        bool verified
    ) {
        require(_logId > 0 && _logId <= logCount, "Invalid log ID");
        
        LogEntry memory entry = logs[_logId];
        return (entry.merkleRoot, entry.timestamp, entry.submitter, entry.verified);
    }
    
    function verifyMerkleRoot(string memory _merkleRoot) public view returns (bool) {
        return merkleRootExists[_merkleRoot];
    }
    
    function getLogCount() public view returns (uint256) {
        return logCount;
    }
    
    function transferOwnership(address newOwner) public onlyOwner {
        require(newOwner != address(0), "New owner cannot be zero address");
        owner = newOwner;
    }
}
```

### 1.4 Compile the Contract
1. Select Solidity compiler (0.8.19 or higher)
2. Click "Compile HospitalLogStorage.sol"
3. Ensure compilation is successful

### 1.5 Deploy to Polygon Amoy
1. Go to "Deploy & Run Transactions" tab
2. Select Environment: "Injected Provider - MetaMask"
3. Connect to Polygon Amoy testnet in MetaMask
4. Select the `HospitalLogStorage` contract
5. Click "Deploy"
6. Confirm transaction in MetaMask
7. **SAVE THE CONTRACT ADDRESS** - you'll need it for configuration

## ⚙️ Step 2: Configure Blockchain in Django Admin

### 2.1 Access Admin Interface
Go to: [http://127.0.0.1:8080/hospital-admin/blockchain-setup/](http://127.0.0.1:8080/hospital-admin/blockchain-setup/)

### 2.2 Configuration Parameters
Fill in the following:

- **Network Name**: `Polygon Amoy`
- **RPC URL**: `https://rpc-amoy.polygon.technology/`
- **Chain ID**: `80002`
- **Contract Address**: `[Your deployed contract address from Step 1.5]`
- **Private Key**: `[Your wallet private key - keep secure!]`
- **Gas Limit**: `500000`
- **Gas Price**: `30` (gwei)

### 2.3 Enable Configuration
- Check ✅ **Is Active**
- Click **Save Configuration**

## 🧪 Step 3: Test Blockchain Integration

### 3.1 Run the Test Script
```bash
cd /home/amadeus/Projects/hospitalmanagement
python test_hybrid_logging.py
```

### 3.2 Expected Results
- ✅ Logging: PASS
- ✅ Merkle: PASS  
- ✅ Verification: PASS
- ✅ Blockchain: PASS (should now work!)

### 3.3 Verify on Blockchain
1. Check transaction on [PolygonScan Amoy](https://amoy.polygonscan.com/)
2. Search for your contract address
3. View submitted log hashes

## 🔍 Step 4: Verify Integration

### 4.1 Admin Dashboard
Visit: [http://127.0.0.1:8080/hospital-admin/verify-logs/](http://127.0.0.1:8080/hospital-admin/verify-logs/)

### 4.2 Check Log Batches
Visit: [http://127.0.0.1:8080/hospital-admin/hospital/logbatch/](http://127.0.0.1:8080/hospital-admin/hospital/logbatch/)

### 4.3 Monitor Activity Logs
Visit: [http://127.0.0.1:8080/hospital-admin/hospital/activitylog/](http://127.0.0.1:8080/hospital-admin/hospital/activitylog/)

## 🔧 Troubleshooting

### Common Issues:

1. **"No active blockchain configuration"**
   - Ensure configuration is saved and marked as active
   - Check RPC URL connectivity

2. **"Gas estimation failed"**
   - Increase gas limit to 1000000
   - Check MATIC balance

3. **"Transaction failed"**
   - Verify contract address is correct
   - Check private key permissions

4. **"Invalid network"**
   - Ensure MetaMask is on Polygon Amoy
   - Verify RPC URL and Chain ID

## 🎯 Success Criteria

When everything is working correctly:
- ✅ Test script shows 4/4 tests passing
- ✅ Admin dashboard shows blockchain submissions
- ✅ Log batches have transaction hashes
- ✅ Smart contract shows submitted Merkle roots

## 🚨 Security Notes

- **Never commit private keys to version control**
- **Use environment variables for sensitive data**
- **Consider using a dedicated wallet for automation**
- **Regularly rotate private keys**
- **Test on testnet before mainnet deployment**

## 📞 Support

If you encounter issues:
1. Check Django logs: `python manage.py runserver`
2. Review blockchain service logs in admin
3. Verify network connectivity to Polygon Amoy
4. Ensure sufficient MATIC balance for gas fees

---

Happy logging! 🏥⛓️
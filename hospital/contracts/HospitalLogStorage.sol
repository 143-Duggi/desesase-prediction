// SPDX-License-Identifier: MIT
pragma solidity ^0.8.19;

/**
 * @title HospitalLogStorage
 * @dev Smart contract for storing hospital activity log hashes on Polygon Amoy
 * @notice This contract stores Merkle root hashes of batched hospital logs for integrity verification
 */
contract HospitalLogStorage {
    
    // Struct to store log information
    struct LogEntry {
        string logHash;      // Merkle root hash of the log batch
        uint256 timestamp;   // Block timestamp when submitted
        address submitter;   // Address that submitted the hash
        uint256 blockNumber; // Block number when submitted
    }
    
    // Array to store all log entries
    LogEntry[] public logEntries;
    
    // Mapping from hash to entry index for quick lookup
    mapping(string => uint256) public hashToIndex;
    
    // Contract owner (hospital admin)
    address public owner;
    
    // Authorized submitters (hospital system addresses)
    mapping(address => bool) public authorizedSubmitters;
    
    // Events
    event LogHashSubmitted(
        address indexed submitter,
        string logHash,
        uint256 timestamp,
        uint256 indexed index
    );
    
    event SubmitterAuthorized(address indexed submitter, bool authorized);
    event OwnershipTransferred(address indexed previousOwner, address indexed newOwner);
    
    // Modifiers
    modifier onlyOwner() {
        require(msg.sender == owner, "Only owner can perform this action");
        _;
    }
    
    modifier onlyAuthorized() {
        require(
            authorizedSubmitters[msg.sender] || msg.sender == owner,
            "Not authorized to submit log hashes"
        );
        _;
    }
    
    modifier validHash(string memory _hash) {
        require(bytes(_hash).length > 0, "Hash cannot be empty");
        require(bytes(_hash).length <= 100, "Hash too long");
        _;
    }
    
    /**
     * @dev Constructor sets the deployer as owner and authorized submitter
     */
    constructor() {
        owner = msg.sender;
        authorizedSubmitters[msg.sender] = true;
        emit SubmitterAuthorized(msg.sender, true);
    }
    
    /**
     * @dev Submit a log hash (Merkle root) to the blockchain
     * @param _logHash The Merkle root hash of the log batch
     */
    function submitLogHash(string memory _logHash) 
        external 
        onlyAuthorized 
        validHash(_logHash) 
    {
        // Check if hash already exists
        require(
            hashToIndex[_logHash] == 0 && 
            (logEntries.length == 0 || 
             keccak256(bytes(logEntries[0].logHash)) != keccak256(bytes(_logHash))),
            "Hash already exists"
        );
        
        // Create new log entry
        LogEntry memory newEntry = LogEntry({
            logHash: _logHash,
            timestamp: block.timestamp,
            submitter: msg.sender,
            blockNumber: block.number
        });
        
        // Store the entry
        logEntries.push(newEntry);
        uint256 index = logEntries.length - 1;
        
        // Update mapping (add 1 to avoid default zero value)
        hashToIndex[_logHash] = index + 1;
        
        emit LogHashSubmitted(msg.sender, _logHash, block.timestamp, index);
    }
    
    /**
     * @dev Get log entry by index
     * @param _index Index of the log entry
     * @return logHash The stored hash
     * @return timestamp When it was submitted
     * @return submitter Who submitted it
     */
    function getLogHash(uint256 _index) 
        external 
        view 
        returns (string memory logHash, uint256 timestamp, address submitter) 
    {
        require(_index < logEntries.length, "Index out of bounds");
        
        LogEntry memory entry = logEntries[_index];
        return (entry.logHash, entry.timestamp, entry.submitter);
    }
    
    /**
     * @dev Get the total number of stored log entries
     * @return The count of log entries
     */
    function getLogCount() external view returns (uint256) {
        return logEntries.length;
    }
    
    /**
     * @dev Check if a hash exists and get its details
     * @param _hash The hash to check
     * @return exists Whether the hash exists
     * @return index Index of the hash (if exists)
     * @return timestamp When it was submitted
     * @return submitter Who submitted it
     */
    function verifyHash(string memory _hash) 
        external 
        view 
        returns (bool exists, uint256 index, uint256 timestamp, address submitter) 
    {
        uint256 storedIndex = hashToIndex[_hash];
        
        if (storedIndex == 0) {
            // Check if it's the first entry (index 0)
            if (logEntries.length > 0 && 
                keccak256(bytes(logEntries[0].logHash)) == keccak256(bytes(_hash))) {
                LogEntry memory entry = logEntries[0];
                return (true, 0, entry.timestamp, entry.submitter);
            }
            return (false, 0, 0, address(0));
        }
        
        // Subtract 1 to get actual index
        uint256 actualIndex = storedIndex - 1;
        LogEntry memory entry = logEntries[actualIndex];
        
        return (true, actualIndex, entry.timestamp, entry.submitter);
    }
    
    /**
     * @dev Get multiple log entries at once
     * @param _startIndex Starting index
     * @param _count Number of entries to retrieve
     * @return An array of log entries
     */
    function getLogEntries(uint256 _startIndex, uint256 _count) 
        external 
        view 
        returns (LogEntry[] memory) 
    {
        require(_startIndex < logEntries.length, "Start index out of bounds");
        
        uint256 endIndex = _startIndex + _count;
        if (endIndex > logEntries.length) {
            endIndex = logEntries.length;
        }
        
        uint256 resultCount = endIndex - _startIndex;
        LogEntry[] memory result = new LogEntry[](resultCount);
        
        for (uint256 i = 0; i < resultCount; i++) {
            result[i] = logEntries[_startIndex + i];
        }
        
        return result;
    }
    
    /**
     * @dev Authorize or deauthorize an address to submit log hashes
     * @param _submitter Address to authorize/deauthorize
     * @param _authorized True to authorize, false to deauthorize
     */
    function setAuthorizedSubmitter(address _submitter, bool _authorized) 
        external 
        onlyOwner 
    {
        require(_submitter != address(0), "Invalid address");
        authorizedSubmitters[_submitter] = _authorized;
        emit SubmitterAuthorized(_submitter, _authorized);
    }
    
    /**
     * @dev Transfer ownership of the contract
     * @param _newOwner Address of the new owner
     */
    function transferOwnership(address _newOwner) external onlyOwner {
        require(_newOwner != address(0), "New owner cannot be zero address");
        
        address previousOwner = owner;
        owner = _newOwner;
        
        // New owner is automatically authorized
        authorizedSubmitters[_newOwner] = true;
        
        emit OwnershipTransferred(previousOwner, _newOwner);
        emit SubmitterAuthorized(_newOwner, true);
    }
    
    /**
     * @dev Check if an address is authorized to submit
     * @param _address Address to check
     * @return True if authorized
     */
    function isAuthorized(address _address) external view returns (bool) {
        return authorizedSubmitters[_address] || _address == owner;
    }
    
    /**
     * @dev Get contract information
     * @return _owner Contract owner
     * @return _logCount Total number of logs
     * @return _contractBalance Contract balance (should be 0 for this use case)
     */
    function getContractInfo() 
        external 
        view 
        returns (address _owner, uint256 _logCount, uint256 _contractBalance) 
    {
        return (owner, logEntries.length, address(this).balance);
    }
    
    /**
     * @dev Emergency function to pause submissions (for upgrades/maintenance)
     * This could be extended with a proper pause mechanism if needed
     */
    bool public paused = false;
    
    modifier whenNotPaused() {
        require(!paused, "Contract is paused");
        _;
    }
    
    function setPaused(bool _paused) external onlyOwner {
        paused = _paused;
    }
    
    // Add the pause modifier to submitLogHash if needed
    function submitLogHashWithPause(string memory _logHash) 
        external 
        onlyAuthorized 
        validHash(_logHash) 
        whenNotPaused 
    {
        // Same implementation as submitLogHash
        // This is an alternative version with pause functionality
        this.submitLogHash(_logHash);
    }
}
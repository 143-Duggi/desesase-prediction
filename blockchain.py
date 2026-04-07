import hashlib
import datetime

class Block:
    def __init__(self, data, prev_hash):
        self.timestamp = str(datetime.datetime.now())
        self.data = data
        self.prev_hash = prev_hash
        self.hash = self.create_hash()

    def create_hash(self):
        value = self.timestamp + self.data + self.prev_hash
        return hashlib.sha256(value.encode()).hexdigest()

# test
if __name__ == "__main__":
    b1 = Block("Patient Fever", "0")
    b2 = Block("Prediction Flu", b1.hash)

    print(b1.hash)
    print(b2.hash)
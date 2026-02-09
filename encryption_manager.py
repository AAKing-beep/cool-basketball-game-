from cryptography.hazmat.primitives.asymmetric import rsa, padding
from cryptography.hazmat.primitives import serialization, hashes
from cryptography.hazmat.primitives.asymmetric.rsa import RSAPrivateKey, RSAPublicKey
import os
from cryptography.hazmat.primitives.ciphers.aead import AESGCM

# There are 2 classes here:
#  RsaEncryptor, AesEncryptor

class RsaEncryptor:

    def generate_private_key(self) -> RSAPrivateKey:
        public_exponent = 65537
        key_size = 2048
        return rsa.generate_private_key(public_exponent, key_size)

    def generate_public_key(self, private_key: RSAPrivateKey) -> RSAPublicKey:
        return private_key.public_key()

    def convert_private_key_to_pem(self, private_key: RSAPrivateKey) -> bytes:
        private_key_as_pem = private_key.private_bytes(encoding=serialization.Encoding.PEM,
                                                       format=serialization.PrivateFormat.TraditionalOpenSSL,
                                                       encryption_algorithm=serialization.NoEncryption())
        return private_key_as_pem

    # Server converts public_key to pem in order to send the public_key
    # to the client (this is called serialization)
    def convert_public_key_to_pem(self, public_key: RSAPublicKey) -> bytes:
        public_key_as_pem = public_key.public_bytes(
                    encoding=serialization.Encoding.PEM,
                    format=serialization.PublicFormat.SubjectPublicKeyInfo)
        return public_key_as_pem

    # Client converts the public key pem received from the server to RSAPublicKey
    # (this is called deserialization)
    def convert_public_key_pem_to_public_key(self, public_key_as_pem: bytes) -> RSAPublicKey:
        public_key = serialization.load_pem_public_key(public_key_as_pem)
        return public_key

    def encrypt_using_public_key(self, public_key: RSAPublicKey, plaintext: bytes) -> bytes:
        ciphertext_bytes = public_key.encrypt(plaintext,
                                                padding=padding.OAEP(
                                                mgf=padding.MGF1(algorithm=hashes.SHA256()),
                                                algorithm=hashes.SHA256(),
                                                label=None)
                                        )
        return ciphertext_bytes

    def decrypt_using_private_key(self, private_key: RSAPrivateKey, ciphertext: bytes) -> bytes:
        decrypted_text_as_bytes = private_key.decrypt(ciphertext,
                                         padding.OAEP(
                                             mgf=padding.MGF1(algorithm=hashes.SHA256()),
                                             algorithm=hashes.SHA256(),
                                             label=None
                                         ))
        return decrypted_text_as_bytes


class AesEncryptor:

    # def generate_symmetric_key_using_os(self) -> bytes:
    #     # Generates a 256-bit (32 bytes) AES symmetric key
    #     symmetric_key = os.urandom(32)
    #     return symmetric_key

    def generate_symmetric_key(self) -> bytes:
        # Generates a 256-bit (32 bytes) AES symmetric key
        symmetric_key_bytes = AESGCM.generate_key(256)
        return symmetric_key_bytes

    # Encryptor sends to the receiver the nonce as cleartext together with the
    # ciphertext
    def generate_nonce(self) -> bytes:
        # Generates a random 12 bytes nonce (GCM recommended size)
        nonce: bytes = os.urandom(12)
        return nonce

    def encrypt(self, plaintext_bytes: bytes, nonce_bytes: bytes, symmetric_key_bytes: bytes) -> bytes:
        aes_gcm = AESGCM(symmetric_key_bytes)
        ciphertext_bytes = aes_gcm.encrypt(nonce_bytes, plaintext_bytes, associated_data=None)
        return ciphertext_bytes

    def decrypt(self, ciphertext: bytes, nonce: bytes, symmetric_key: bytes) -> bytes:
        aes_gcm = AESGCM(symmetric_key)
        decrypted_text_bytes: bytes = aes_gcm.decrypt(nonce, ciphertext, associated_data=None)
        return decrypted_text_bytes


if __name__ == '__main__':

    print("==========  <start> RSA Encryption ======================")

    plaintext_str: str = "I'm using asymmetric encryption"
    plaintext_bytes = plaintext_str.encode()
    print(f"Plaintext_str is: {plaintext_str}")
    print(f"Plaintext bytes as hexstring is: {plaintext_bytes.hex()}")


    print("Server generates public key and private key and converts the public key to PEM text format")

    rsa_encryptor = RsaEncryptor()

    # Testing how server generates the private key and the public key
    private_key = rsa_encryptor.generate_private_key()
    public_key = rsa_encryptor.generate_public_key(private_key)
    public_key_as_pem = rsa_encryptor.convert_public_key_to_pem(public_key)
    # private_key_as_pem = encryption_manager.convert_private_key_to_pem(private_key)
    # print(f"Private key as pem: {private_key_as_pem.decode()}")
    print(f"Public key as pem: {public_key_as_pem.decode()}")

    # Testing how server publishes public key as pem to all clients
    # and client uses the public_key for encrypting its message to the server
    # then server uses its private key for decrypting the message from the client
    public_key_from_pem = rsa_encryptor.convert_public_key_pem_to_public_key(public_key_as_pem)
    ciphertext_from_client = rsa_encryptor.encrypt_using_public_key(public_key_from_pem, plaintext_bytes)
    print(f"ciphertext from client (bytes as hex string): {ciphertext_from_client.hex()}")

    # We assume client sends its ciphertext to the server
    decrypted_text_bytes: bytes = rsa_encryptor.decrypt_using_private_key(private_key, ciphertext_from_client)
    print("Decrypted text bytes:", decrypted_text_bytes)
    print("Decrypted text string:", decrypted_text_bytes.decode())

    print("==========  <end> RSA Encryption ======================\n\n")

    print("==========  <start> AES Encryption ======================")

    plaintext_str: str = "I'm using symmetric encryption"
    plaintext_bytes = plaintext_str.encode()
    print(f"Plaintext_str is: {plaintext_str}")
    print(f"Plaintext bytes as hexstring is: {plaintext_bytes.hex()}")

    aesEncryptor = AesEncryptor()
    nonce_bytes = aesEncryptor.generate_nonce()
    print("Nonce bytes as hexstring:", nonce_bytes.hex())
    symmetric_key = aesEncryptor.generate_symmetric_key()
    print("Symmetric key bytes as hexstring:", symmetric_key.hex())
    ciphertext_bytes = aesEncryptor.encrypt(plaintext_bytes, nonce_bytes, symmetric_key)
    print("ciphertext bytes as hexstring:", ciphertext_bytes.hex())
    decrypted_text_bytes = aesEncryptor.decrypt(ciphertext_bytes, nonce_bytes, symmetric_key)
    print("Decrypted text bytes:", decrypted_text_bytes)
    print("Decrypted text string:", decrypted_text_bytes.decode())

    print("==========  <END> AES Encryption ======================")



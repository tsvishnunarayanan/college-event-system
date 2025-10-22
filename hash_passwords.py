import bcrypt
def hash_pw(plain):
    return bcrypt.hashpw(plain.encode(), bcrypt.gensalt()).decode()
if __name__ == '__main__':
    print("alice:", hash_pw("alicepass"))
    print("bob:", hash_pw("bobpass"))
    print("admin:", hash_pw("adminpass"))
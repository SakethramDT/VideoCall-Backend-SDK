import time, hmac, hashlib, base64

TURN_SECRET = "D!G!t@l^|r|_|$''Auth_secret@*jk)26i9GHjs';NHkskj%^290_-===+++"
user_id = "testuser"
room_id = "testroom"

expiry = int(time.time()) + 600
username = f"{expiry}:{user_id}:{room_id}"

password = base64.b64encode(
    hmac.new(
        TURN_SECRET.encode(),
        username.encode(),
        hashlib.sha1
    ).digest()
).decode()

print("USERNAME =", username)
print("PASSWORD =", password)

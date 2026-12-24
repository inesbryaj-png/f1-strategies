from werkzeug.security import generate_password_hash, check_password_hash

empreinte = generate_password_hash("test1234")
print(empreinte)

print(check_password_hash(empreinte, "test1234"))
print(check_password_hash(empreinte, "bonjour"))
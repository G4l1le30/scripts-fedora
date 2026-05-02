import keyring

keyring.set_password("Service", "Username", "Passsword")

password = keyring.get_password("Service", "Username")

import time

# Struktur data: { user_id: {"credits": 10, "last_reset": timestamp} }
user_data = {}

def check_and_deduct_credit(user_id):
    current_time = time.time()
    one_day = 86400  # 24 jam dalam detik
    
    if user_id not in user_data:
        user_data[user_id] = {"credits": 10, "last_reset": current_time}
        
    # Reset harian jika sudah lewat 24 jam
    if current_time - user_data[user_id]["last_reset"] >= one_day:
        user_data[user_id]["credits"] = 10
        user_data[user_id]["last_reset"] = current_time
        
    if user_data[user_id]["credits"] > 0:
        user_data[user_id]["credits"] -= 1
        return True, user_data[user_id]["credits"]
    else:
        return False, 0

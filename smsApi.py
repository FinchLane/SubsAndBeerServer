from venv import logger

import requests

API_ID = '-'

def send_sms(phone_number, client_ip):
    url = f"https://sms.ru/code/call?phone={phone_number}&ip={client_ip}&api_id={API_ID}"

    logger.info(f"Request to send a code: {phone_number}, {client_ip}")

    response = requests.get(url)
    data = response.json()

    if data['status'] == 'OK':
        logger.info(f"SMS sent to {phone_number}, call ID: {data['call_id']}")
        return data['code'], data['call_id'], data['cost'], data['balance']
    else:
        logger.error(f"Failed to send SMS to {phone_number}: {data}")
        return None, None, None, None
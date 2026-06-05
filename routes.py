from flask import Blueprint, request, jsonify, send_from_directory, current_app
from flask_jwt_extended import create_access_token, decode_token, jwt_required, get_jwt

from extensions import db, jwt
from models import (
    User, ProfilePicture, VerificationCode, UserSession,
    NotificationToken, Category, PaymentMethod, Subscription,
    CategoryTemplate, Template, TemplatePlans, Family, FamilyMember
)
from datetime import timedelta, datetime
import os
import time
from werkzeug.utils import secure_filename
import smsApi
from utils import allowed_file
import config

main = Blueprint('main', __name__)
blacklist = set()

@jwt.token_in_blocklist_loader
def check_if_token_is_revoked(jwt_header, jwt_payload):
    jti = jwt_payload['jti']
    return jti in blacklist

@main.route('/images/<filename>')
def image(filename):
    return send_from_directory('images', filename)

@main.route('/images/profile/<filename>')
def image_profile(filename):
    return send_from_directory('images/profile', filename)

@main.route('/send_sms', methods=['POST'])
def send_sms():
    data = request.get_json()
    phone_number = data['phoneNumber']
    client_ip = data['ipAddress']

    code, call_id, cost, balance = smsApi.send_sms(phone_number, client_ip)

    if code:
        expiration_time = datetime.utcnow() + timedelta(minutes=5)

        existing_verification = VerificationCode.query.filter_by(phone_number=phone_number).first()

        if existing_verification:

            existing_verification.code = code
            existing_verification.expires_at = expiration_time
            db.session.commit()
            current_app.logger.info(
                f"Verification code updated for {phone_number}. Code: {code}. Call ID: {call_id}. Cost: {cost}. "
                f"Balance: {balance}. Expiration time: {expiration_time}"
            )
        else:

            verification = VerificationCode(phone_number=phone_number, code=code, expires_at=expiration_time)
            db.session.add(verification)
            db.session.commit()
            current_app.logger.info(f"Verification code sent to {phone_number}. Code: {code}. Call ID: {call_id}. Cost: {cost}. Balance: {balance}. Expiration time: {expiration_time}")

        return jsonify(message="SMS sending"), 200
    else:
        current_app.logger.error(f"Failed to send SMS to {phone_number}")
        return jsonify(message="Failed to send SMS to {}".format(phone_number)), 500

@main.route('/verify_code', methods=['POST'])
def verify_code():
    data = request.get_json()
    phone_number = data['phoneNumber']
    entered_code = data['code']
    device_name = data.get('deviceName')
    app_version = data.get('appVersion')
    ip_address = data.get('ipAddress')

    verification = (
        VerificationCode
                    .query
                    .filter_by(phone_number=phone_number)
                    .order_by(VerificationCode.id.desc())
                    .first()
    )

    if verification and verification.code == entered_code and verification.expires_at > datetime.utcnow():
        user = User.query.filter_by(phone_number=phone_number).first()
        if not user:
            user = User(phone_number=phone_number)
            db.session.add(user)
            db.session.commit()
            current_app.logger.info(f"User {phone_number} registered automatically after verification")

        access_token = create_access_token(identity=phone_number)
        expiration_time = datetime.utcnow() + timedelta(hours=48)
        token_data = decode_token(access_token)
        session_token = token_data['jti']

        db.session.delete(verification)
        db.session.add(
            UserSession(
                user_id=user.id,
                device_name=device_name,
                app_version=app_version,
                ip_address=ip_address,
                session_token=session_token,
                expires_at=expiration_time,
            )
        )
        db.session.commit()
        return jsonify(accessToken=access_token), 200
    else:
        current_app.logger.error(f"Verification failed for {phone_number}: incorrect or expired code")
        return jsonify(message="Invalid or expired code"), 400

@main.route('/profile', methods=['GET'])
@jwt_required()
def profile():
    identity = get_jwt()['sub']
    user = User.query.filter_by(phone_number=identity).first()

    if user:
        profile_picture = ProfilePicture.query.filter_by(user_id=user.id).first()
        return jsonify({
            'id': user.id,
            'phoneNumber': user.phone_number,
            'firstName': user.first_name,
            'lastName': user.last_name,
            'middleName': user.middle_name,
            'email': user.email,
            'birthday': user.birthday.strftime('%d.%m.%Y') if user.birthday else None,
            'profilePicture': profile_picture.picture_url if profile_picture else None,
        }), 200
    else:
        current_app.logger.error(f"User {identity} not found")
        return jsonify(message="User not found"), 404

@main.route('/profile/logout', methods=['POST'])
@jwt_required()
def logout():
    phone_number = get_jwt()['sub']
    jti = get_jwt()['jti']

    user = User.query.filter_by(phone_number=phone_number).first()

    if user:
        session = UserSession.query.filter_by(user_id=user.id, session_token=jti).first()

        if session:
            db.session.delete(session)
            db.session.commit()
            current_app.logger.info(f"Session {jti} for user {phone_number} successfully deleted")

        blacklist.add(jti)
        return jsonify(message="Successfully logged out and session deleted"), 200
    else:
        return jsonify(message="User not found"), 404

@main.route("/profile/delete_account", methods=['DELETE'])
@jwt_required()
def delete_account():
    identity = get_jwt()['sub']
    user = User.query.filter_by(phone_number=identity).first()
    if user:
        ProfilePicture.query.filter_by(user_id=user.id).delete()
        db.session.delete(user)
        db.session.commit()
        current_app.logger.info(f"User {identity} deleted successfully")
        return jsonify(message="Successfully deleted account"), 200
    else:
        current_app.logger.error(f"User {identity} not found")
        return jsonify(message="User not found"), 404

@main.route('/profile/update_full_name', methods=['PUT'])
@jwt_required()
def update_full_name():
    data = request.get_json()
    identity = get_jwt()['sub']
    user = User.query.filter_by(phone_number=identity).first()
    if user:
        user.first_name = data['firstName']
        user.last_name = data['lastName']
        user.middle_name = data['middleName']
        db.session.commit()
        current_app.logger.info(f"User {identity} updated name")
        return jsonify(message="success"), 200
    else:
        current_app.logger.error(f"User {identity} not found")
        return jsonify(message="User not found"), 404

@main.route('/profile/update_phone_number', methods=['PUT'])
@jwt_required()
def update_phone_number():
    data = request.get_json()
    identity = get_jwt()['sub']
    user = User.query.filter_by(phone_number=identity).first()

@main.route('/profile/update_email', methods=['PUT'])
@jwt_required()
def update_email():
    data = request.get_json()
    identity = get_jwt()['sub']
    user = User.query.filter_by(phone_number=identity).first()
    if user:
        user.email = data['data']
        db.session.commit()
        current_app.logger.info(f"User {identity} updated email")
        return jsonify(message="Email updated success"), 200
    else:
        current_app.logger.error(f"User {identity} not found")
        return jsonify(message="User not found"), 404

@main.route('/profile/update_birthday', methods=['PUT'])
@jwt_required()
def update_birthday():
    data = request.get_json()
    identity = get_jwt()['sub']
    user = User.query.filter_by(phone_number=identity).first()

    if user:
        try:
            birthday_str = data['data']
            birthday_date = datetime.strptime(birthday_str, '%d.%m.%Y').strftime('%Y-%m-%d')
            user.birthday = birthday_date
            db.session.commit()
            current_app.logger.info(f"User {identity} updated birthday")
            return jsonify(message="success"), 200
        except ValueError:
            current_app.logger.error(f"Invalid date format: {data['data']}")
            return jsonify(message="Invalid date format"), 400
    else:
        current_app.logger.error(f"User {identity} not found")
        return jsonify(message="User not found"), 404

@main.route('/profile/update_photo', methods=['POST'])
@jwt_required()
def update_photo():
    identity = get_jwt()['sub']
    user = User.query.filter_by(phone_number=identity).first()

    if 'photo' not in request.files:
        return jsonify(message="No photo part"), 400

    file = request.files['photo']

    if file.filename == '':
        return jsonify(message="No selected file"), 400

    if file and allowed_file(file.filename):
        filename = secure_filename(file.filename)
        name, ext = os.path.splitext(filename)
        unique_name = f"{name}_{user.id}_{int(time.time())}{ext}"

        file_path = os.path.join(current_app.config['PROFILE_IMG_DIR'], unique_name)
        file.save(file_path)
        picture_url = f"images/profile/{unique_name}"

        profile_pic = ProfilePicture.query.filter_by(user_id=user.id).first()
        if not profile_pic:
            profile_pic = ProfilePicture(user_id=user.id, picture_url=picture_url)
            db.session.add(profile_pic)
        else:
            profile_pic.picture_url = picture_url

        db.session.commit()

        return jsonify({"picture_url": picture_url}), 200

    return jsonify(message="File type not allowed"), 400

@main.route('/session', methods=['GET'])
@jwt_required()
def get_session():
    identity = get_jwt()['sub']
    token = get_jwt()['jti']
    user = User.query.filter_by(phone_number=identity).first()

    if user:
        sessions = UserSession.query.filter_by(user_id=user.id).all()
        session_data = [{
            'id': session.id,
            'deviceName': session.device_name,
            'appVersion': session.app_version,
            'startedAt': session.started_at.strftime('%d.%m.%Y %H:%M'),
            'expiresAt': session.expires_at.strftime('%d.%m.%Y %H:%M'),
            'isCurrent': session.session_token == token
        } for session in sessions]

        return jsonify(sessions=session_data), 200
    else:
        return jsonify(message="User not found"), 404

@main.route('/sessions/delete/<int:id>', methods=['DELETE'])
@jwt_required()
def delete_session(id):
    identity = get_jwt()['sub']
    user = User.query.filter_by(phone_number=identity).first()

    if user:
        session = UserSession.query.filter_by(id=id, user_id=user.id).first()
        if session:
            blacklist.add(session.session_token)
            notification_token = NotificationToken.query.filter_by(user_sesion_id=session.id).first()
            if notification_token:
                db.session.delete(notification_token)
            db.session.delete(session)
            db.session.commit()
            return jsonify(message="Session deleted"), 200
        else:
            return jsonify(message="Session not found"), 404
    else:
        return jsonify(message="User not found"), 404


@main.route('/sessions/delete_all_except_current', methods=['DELETE'])
@jwt_required()
def delete_all_sessions_except_current():
    identity = get_jwt()['sub']
    user = User.query.filter_by(phone_number=identity).first()
    current_token = get_jwt()['jti']

    if user:
        sessions = UserSession.query.filter_by(user_id=user.id).all()
        for session in sessions:
            if session.session_token != current_token:
                notification_token = NotificationToken.query.filter_by(user_sesion_id=session.id).first()
                if notification_token:
                    db.session.delete(notification_token)
                blacklist.add(session.session_token)
                db.session.delete(session)

        db.session.commit()
        return jsonify(message="All other sessions deleted"), 200
    else:
        return jsonify(message="User not found"), 404

@main.route('/updateNotificationToken', methods=['POST'])
@jwt_required()
def update_notification_token():
    token = get_jwt()['jti']

    session = UserSession.query.filter_by(session_token=token).first()

    if not session:
        return jsonify(message="Session not found"), 404

    data = request.get_json()
    new_notify_token = data['token']

    # Получаем токен уведомлений, если уже существует
    notify_token = NotificationToken.query.filter_by(user_session_id=session.id).first()

    if notify_token:
        notify_token.token = new_notify_token
        notify_token.last_update = datetime.utcnow()
    else:
        notify_token = NotificationToken(
            user_session_id=session.id,
            token=new_notify_token,
            last_update=datetime.utcnow()
        )
        db.session.add(notify_token)

    db.session.commit()

    return jsonify(message="Notification token added/updated successfully")

@main.route('/addSubscription', methods=['PUT'])
@jwt_required()
def add_subscription():
    identity = get_jwt()['sub']
    user = User.query.filter_by(phone_number=identity).first()
    if not user:
        return jsonify(message="User not found"), 404

    data = request.get_json()
    client_id = data['id']

    subscription = Subscription.query.filter_by(user_id=user.id, client_id=client_id).first()

    category = None
    if data.get('categoryId'):
        category = Category.query.filter_by(user_id=user.id, client_id=data.get('categoryId')).first()
    payment_method = None
    if data.get('paymentMethodId'):
        payment_method = PaymentMethod.query.filter_by(user_id=user.id, client_id=data.get('paymentMethodId')).first()

    start_date = datetime.strptime(data['startDate'], '%Y-%m-%d').date()
    next_payment_date = datetime.strptime(data['nextPaymentDate'], '%Y-%m-%d').date()

    if subscription:
        subscription.name = data['name']
        subscription.icon_source = data['iconSource']
        subscription.background_color = data['backgroundColor']
        subscription.amount = data['amount']
        subscription.currency = data['currency']
        subscription.period = data['period']
        subscription.interval = data['interval']
        subscription.start_date = start_date
        subscription.next_payment_date = next_payment_date
        subscription.category_id = category.id if category else None
        subscription.payment_method_id = payment_method.id if payment_method else None
        subscription.cancel_url = data.get('cancelUrl')
        subscription.is_archive = data['isArchive']
    else:
        subscription = Subscription(
            user_id=user.id,
            client_id=client_id,
            name=data['name'],
            icon_source=data['iconSource'],
            background_color=data['backgroundColor'],
            amount=data['amount'],
            currency=data['currency'],
            period=data['period'],
            interval=data['interval'],
            start_date=start_date,
            next_payment_date=next_payment_date,
            category_id=category.id if category else None,
            payment_method_id=payment_method.id if payment_method else None,
            cancel_url=data.get('cancelUrl'),
            is_archive=data['isArchive']
        )
        db.session.add(subscription)
    db.session.commit()
    return jsonify(message="Subscription added successfully",
                   timestamp=int(datetime.utcnow().timestamp() * 1000)), 200

@main.route('/updateSubscription', methods=['PUT'])
@jwt_required()
def update_subscription():
    identity = get_jwt()['sub']
    user = User.query.filter_by(phone_number=identity).first()
    if not user:
        return jsonify(message="User not found"), 404

    data = request.get_json()
    subscription = Subscription.query.filter_by(user_id=user.id, client_id=data['id']).first()
    if not subscription:
        return jsonify(message="Subscription not found"), 404

    category = None
    if data.get('categoryId'):
        category = Category.query.filter_by(user_id=user.id, client_id=data.get('categoryId')).first()
    payment_method = None
    if data.get('paymentMethodId'):
        payment_method = PaymentMethod.query.filter_by(user_id=user.id, client_id=data.get('paymentMethodId')).first()

    # Преобразуем даты
    start_date = datetime.strptime(data['startDate'], '%Y-%m-%d').date()
    next_payment_date = datetime.strptime(data['nextPaymentDate'], '%Y-%m-%d').date()

    subscription.name = data['name']
    subscription.icon_source = data['iconSource']
    subscription.background_color = data['backgroundColor']
    subscription.amount = data['amount']
    subscription.currency = data['currency']
    subscription.period = data['period']
    subscription.interval = data['interval']
    subscription.start_date = start_date
    subscription.next_payment_date = next_payment_date
    subscription.category_id = category.id if category else None
    subscription.payment_method_id = payment_method.id if payment_method else None
    subscription.cancel_url = data.get('cancelUrl')
    subscription.is_archive = data['isArchive']
    db.session.commit()
    return jsonify(message="Subscription updated successfully",
                   timestamp=int(datetime.utcnow().timestamp() * 1000)), 200


@main.route('/deleteSubscription/<id>', methods=['DELETE'])
@jwt_required()
def delete_subscription(id):
    identity = get_jwt()['sub']
    user = User.query.filter_by(phone_number=identity).first()
    if not user:
        return jsonify(message="User not found"), 404

    subscription = Subscription.query.filter_by(user_id=user.id, client_id=id).first()
    if not subscription:
        return jsonify(message="Subscription not found"), 404

    subscription.is_deleted = True
    db.session.commit()
    return jsonify(message="Subscription deleted successfully"), 200

@main.route('/addCategory', methods=['PUT'])
@jwt_required()
def add_category():
    identity = get_jwt()['sub']
    user = User.query.filter_by(phone_number=identity).first()
    if not user:
        return jsonify(message="User not found"), 404

    data = request.get_json()
    client_id = data['id']

    category = Category.query.filter_by(user_id=user.id, client_id=client_id).first()
    if category:
        category.name = data['name']
    else:
        category = Category(
            user_id=user.id,
            client_id=client_id,
            name=data['name']
        )
        db.session.add(category)

    db.session.commit()
    return jsonify(message="Category added/updated successfully",
                   timestamp=int(datetime.utcnow().timestamp() * 1000)), 200

@main.route('/updateCategory', methods=['PUT'])
@jwt_required()
def update_category():
    identity = get_jwt()['sub']
    user = User.query.filter_by(phone_number=identity).first()
    if not user:
        return jsonify(message="User not found"), 404

    data = request.get_json()
    category = Category.query.filter_by(user_id=user.id, client_id=data['id']).first()
    if not category:
        return jsonify(message="Category not found"), 404

    category.name = data['name']
    db.session.commit()
    return jsonify(message="Category updated successfully", timestamp=int(datetime.utcnow().timestamp() * 1000)), 200

@main.route('/deleteCategory/<id>', methods=['DELETE'])
@jwt_required()
def delete_category(id):
    identity = get_jwt()['sub']
    user = User.query.filter_by(phone_number=identity).first()
    if not user:
        return jsonify(message="User not found"), 404

    category = Category.query.filter_by(user_id=user.id, client_id=id).first()
    if not category:
        return jsonify(message="Category not found"), 404

    #db.session.delete(category)
    category.is_deleted = True
    db.session.commit()
    return jsonify(message="Category deleted successfully"), 200

@main.route('/addPaymentMethod', methods=['PUT'])
@jwt_required()
def add_payment_method():
    identity = get_jwt()['sub']
    user = User.query.filter_by(phone_number=identity).first()
    if not user:
        return jsonify(message="User not found"), 404

    data = request.get_json()
    client_id = data['id']

    payment_method = PaymentMethod.query.filter_by(user_id=user.id, client_id=client_id).first()
    if payment_method:
        payment_method.name = data['name']
    else:
        payment_method = PaymentMethod(
            user_id=user.id,
            client_id=client_id,
            name=data['name']
        )
        db.session.add(payment_method)

    db.session.commit()
    return jsonify(message="Payment method added/updated successfully",
                   timestamp=int(datetime.utcnow().timestamp() * 1000)), 200

@main.route('/updatePaymentMethod', methods=['PUT'])
@jwt_required()
def update_payment_method():
    identity = get_jwt()['sub']
    user = User.query.filter_by(phone_number=identity).first()
    if not user:
        return jsonify(message="User not found"), 404

    data = request.get_json()
    payment_method = PaymentMethod.query.filter_by(user_id=user.id, client_id=data['id']).first()
    if not payment_method:
        return jsonify(message="Payment method not found"), 404

    payment_method.name = data['name']
    db.session.commit()
    return jsonify(message="Payment method updated successfully",
                   timestamp=int(datetime.utcnow().timestamp() * 1000)), 200

@main.route('/deletePaymentMethod/<id>', methods=['DELETE'])
@jwt_required()
def delete_payment_method(id):
    identity = get_jwt()['sub']
    user = User.query.filter_by(phone_number=identity).first()
    if not user:
        return jsonify(message="User not found"), 404

    payment_method = PaymentMethod.query.filter_by(user_id=user.id, client_id=id).first()
    if not payment_method:
        return jsonify(message="Payment method not found"), 404

    #db.session.delete(payment_method)
    payment_method.is_deleted = True
    db.session.commit()
    return jsonify(message="Payment method deleted successfully"), 200


@main.route('/templates', methods=['GET'])
def get_templates():

    categories = CategoryTemplate.query.all()
    templates = Template.query.all()
    plans = TemplatePlans.query.all()

    serialized_categories = [
        {"id": c.id, "name": c.name}
        for c in categories
    ]

    serialized_templates = [
        {
            "id": t.id,
            "name": t.name,
            "iconSource": t.icon_source,
            "cancelUrl": t.cancel_url,
            "categoryId": t.category_id,
            "isPopular": t.is_popular
        }
        for t in templates
    ]

    serialized_plans = [
        {
            "id": p.id,
            "name": p.name,
            "templateId": p.template_id,
            "amount": p.amount,
            "interval": p.interval,
            "period": p.period
        }
        for p in plans
    ]

    return jsonify({
        "categories": serialized_categories,
        "templates": serialized_templates,
        "plans": serialized_plans
    }), 200

@main.route('/createFamily', methods=['PUT'])
@jwt_required()
def create_family():
    identity = get_jwt()['sub']
    user = User.query.filter_by(phone_number=identity).first()
    if not user:
        return jsonify(message="User not found"), 404

    data = request.get_json()
    family = Family(
        name = data['name']
    )
    db.session.add(family)
    family_member = FamilyMember(
        user_id = user.id,
        family_id = family.id,
        role = "owner"
    )
    db.session.add(family_member)
    db.session.commit()
    return jsonify({
        "id": family.id,
        "name": family.name,
        "createdAt": int(family.created_at.timestamp() * 1000)
    }), 200



@main.route('/syncData', methods=['GET'])
@jwt_required()
def get_sync_data():
    identity = get_jwt()['sub']
    user = User.query.filter_by(phone_number=identity).first()
    if not user:
        return jsonify(message="User not found"), 404

    last_sync_time = request.args.get('lastSyncTime', type=int, default=0)
    sync_time = datetime.fromtimestamp(last_sync_time / 1000)

    subscriptions = Subscription.query.filter(
        Subscription.user_id == user.id,
        Subscription.is_deleted == False,
        Subscription.last_modified > sync_time
    ).all()
    categories = Category.query.filter(
        Category.user_id == user.id,
        Category.is_deleted == False,
        Category.last_modified > sync_time
    ).all()
    payment_methods = PaymentMethod.query.filter(
        PaymentMethod.user_id == user.id,
        PaymentMethod.is_deleted == False,
        PaymentMethod.last_modified > sync_time
    ).all()

    deleted_categories = Category.query.filter(
        Category.user_id == user.id,
        Category.is_deleted == True,
        Category.last_modified > sync_time
    ).all()
    deleted_payment_methods = PaymentMethod.query.filter(
        PaymentMethod.user_id == user.id,
        PaymentMethod.is_deleted == True,
        PaymentMethod.last_modified > sync_time
    ).all()
    deleted_subscriptions = Subscription.query.filter(
        Subscription.user_id == user.id,
        Subscription.is_deleted == True,
        Subscription.last_modified > sync_time
    )

    result = {
        "categories": [
            {
                "id": c.client_id,
                "name": c.name,
                "lastServerSyncTime": int(c.last_modified.timestamp() * 1000)} for c in categories
        ],
        "paymentMethods": [
            {
                "id": p.client_id,
                "name": p.name,
                "lastServerSyncTime": int(p.last_modified.timestamp() * 1000)} for p in payment_methods
        ],
        "subscriptions": [{
            "id": s.client_id,
            "name": s.name,
            "iconSource": s.icon_source,
            "backgroundColor": s.background_color,
            "amount": s.amount,
            "currency": s.currency,
            "period": s.period,
            "interval": s.interval,
            "startDate": s.start_date.isoformat(),
            "nextPaymentDate": s.next_payment_date.isoformat(),
            "categoryId": (db.session.get(Category, s.category_id).client_id
                           if s.category_id and db.session.get(Category, s.category_id) else None),
            "paymentMethodId": (db.session.get(PaymentMethod, s.payment_method_id).client_id
                                if s.payment_method_id and db.session.get(PaymentMethod, s.payment_method_id) else None),
            "cancelUrl": s.cancel_url,
            "isArchive": s.is_archive,
            "lastServerSyncTime": int(s.last_modified.timestamp() * 1000)
        } for s in subscriptions],
        "deletedCategories" : [c.client_id for c in deleted_categories],
        "deletedPaymentMethods": [c.client_id for c in deleted_payment_methods],
        "deletedSubscriptions": [c.client_id for c in deleted_subscriptions],
        "timestamp": int(datetime.utcnow().timestamp() * 1000)
    }
    return jsonify(result), 200

@main.route('/')
def index():
    return 'Сервер Силовича!'
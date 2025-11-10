from flask import Flask, render_template, request, redirect, url_for, session, flash, jsonify
from flask_sqlalchemy import SQLAlchemy

app = Flask(__name__)
app.secret_key = 'your_secret_key'
app.config['SQLALCHEMY_DATABASE_URI'] = 'sqlite:///database.db'
db = SQLAlchemy(app)

class User(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(120), unique=True)
    password = db.Column(db.String(120))
    role = db.Column(db.String(20))
    location = db.Column(db.String(100))

class Prescription(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    doctor_id = db.Column(db.Integer)
    patient_id = db.Column(db.Integer)
    illness = db.Column(db.String(200))
    medication = db.Column(db.String(120))
    dosage = db.Column(db.String(80))
    urgency = db.Column(db.String(40))

class Order(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    prescription_id = db.Column(db.Integer)
    patient_id = db.Column(db.Integer)
    pharmacy_id = db.Column(db.Integer)
    address = db.Column(db.String(120))
    cost = db.Column(db.String(20))
    status = db.Column(db.String(40), default="pending")

class Message(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    sender_id = db.Column(db.Integer)
    receiver_id = db.Column(db.Integer)
    order_id = db.Column(db.Integer)
    content = db.Column(db.String(1000))
    timestamp = db.Column(db.String(120))

class Dispatch(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    order_id = db.Column(db.Integer)
    drone_id = db.Column(db.String(120))
    status = db.Column(db.String(60))
    route = db.Column(db.String(240))
    cost = db.Column(db.String(20))

def init_db():
    with app.app_context():
        db.create_all()
        # Only add demo users if not existing yet
        if not User.query.filter_by(name='doc1').first():
            db.session.add_all([
                User(name='doc1', password='pass123', role='doctor', location='Chennai'),
                User(name='Afrana', password='patient123', role='patient', location='Madurai'),
                User(name='pharma1', password='pharm123', role='pharmacy', location='Chennai'),
                User(name='drone1', password='drone123', role='drone', location='Chennai'),
            ])
            db.session.commit()

TN_LOC_COORDS = {
    "Chennai": [13.08, 80.27],
    "Madurai": [9.93, 78.12],
    "Coimbatore": [11.01, 76.97]
}

@app.route('/')
def index():
    return render_template("index.html")

@app.route('/login', methods=['GET', 'POST'])
def login():
    if request.method == 'POST':
        uname = request.form['username']
        pwd = request.form['password']
        user = User.query.filter_by(name=uname, password=pwd).first()
        if user:
            session['user_id'] = user.id
            session['role'] = user.role
            session['location'] = user.location
            flash('Welcome, {}'.format(user.name))
            return redirect(url_for('dashboard'))
        else:
            flash('Invalid credentials')
            return redirect(url_for('login'))
    return render_template("login.html")

@app.route('/dashboard', methods=['GET', 'POST'])
def dashboard():
    role = session.get('role')
    uid = session.get('user_id')
    if not role:
        return redirect(url_for('login'))
    data = {}
    if role == 'doctor':
        patients = User.query.filter_by(role='patient').all()
        prescriptions = Prescription.query.filter_by(doctor_id=uid).all()
        messages = Message.query.filter_by(receiver_id=uid).all()
        if request.method == 'POST' and 'prescribe' in request.form:
            patient_id = int(request.form['patient_id'])
            illness = request.form['illness']
            medication = request.form['medication']
            dosage = request.form['dosage']
            urgency = request.form['urgency']
            new_pres = Prescription(doctor_id=uid, patient_id=patient_id,
                                    illness=illness, medication=medication, dosage=dosage, urgency=urgency)
            db.session.add(new_pres)
            db.session.commit()
            content = f'Prescription received: {medication} for {illness}'
            db.session.add(Message(sender_id=uid, receiver_id=patient_id, order_id=0, content=content, timestamp="now"))
            db.session.commit()
            flash('Prescription sent to patient successfully!')
            return redirect(url_for('dashboard'))
        data.update({'patients': patients, 'prescriptions': prescriptions, 'messages': messages})
    elif role == 'patient':
        pres_list = Prescription.query.filter_by(patient_id=uid).all()
        orders = Order.query.filter_by(patient_id=uid).all()
        messages = Message.query.filter_by(receiver_id=uid).all()
        pharmacies = User.query.filter_by(role='pharmacy').all()
        if request.method == 'POST' and 'order' in request.form:
            pres_id = int(request.form['prescription_id'])
            pharmacy_id = int(request.form['pharmacy_id'])
            address = request.form['address']
            cost = "150"
            order = Order(prescription_id=pres_id, patient_id=uid, pharmacy_id=pharmacy_id, address=address, cost=cost)
            db.session.add(order)
            db.session.commit()
            pres = Prescription.query.get(pres_id)
            content = f'Order placed for {pres.medication} to {address}'
            db.session.add(Message(sender_id=uid, receiver_id=pharmacy_id, order_id=order.id, content=content, timestamp="now"))
            db.session.commit()
            flash('Order placed and sent to pharmacy!')
            return redirect(url_for('dashboard'))
        data.update({'prescriptions': pres_list, 'orders': orders, 'messages': messages, 'pharmacies': pharmacies})
    elif role == 'pharmacy':
        orders = Order.query.filter_by(pharmacy_id=uid).all()
        messages = Message.query.filter_by(receiver_id=uid).all()
        if request.method == 'POST' and 'dispatch' in request.form:
            order_id = int(request.form['order_id'])
            drone_id = User.query.filter_by(role='drone').first().id
            order = Order.query.get(order_id)
            route = f"{session.get('location')} to {User.query.get(order.patient_id).location}"
            new_dispatch = Dispatch(order_id=order_id, drone_id=drone_id, status="in_transit", route=route, cost=order.cost)
            db.session.add(new_dispatch)
            db.session.commit()
            content = f'Pickup from Pharmacy to {order.address}'
            db.session.add(Message(sender_id=uid, receiver_id=drone_id, order_id=order_id, content=content, timestamp="now"))
            db.session.commit()
            flash("Medicine dispatched to drone!")
            return redirect(url_for('dashboard'))
        data.update({'orders': orders, 'messages': messages})
    elif role == 'drone':
        dispatches = Dispatch.query.all()
        messages = Message.query.filter_by(receiver_id=uid).all()
        routes = []
        for dp in dispatches:
            order = Order.query.get(dp.order_id)
            pharmacy = User.query.get(order.pharmacy_id)
            patient = User.query.get(order.patient_id)
            pickup = TN_LOC_COORDS.get(pharmacy.location, TN_LOC_COORDS["Chennai"])
            delivery = TN_LOC_COORDS.get(patient.location, TN_LOC_COORDS["Madurai"])
            route_info = {'order_id': dp.order_id, 'pickup': pickup, 'delivery': delivery, 'route': dp.route, 'status': dp.status, 'cost': dp.cost}
            routes.append(route_info)
        if request.method == 'POST' and 'status_update' in request.form:
            order_id = int(request.form['order_id'])
            dispatch = Dispatch.query.filter_by(order_id=order_id).first()
            dispatch.status = request.form['new_status']
            db.session.commit()
            order = Order.query.get(order_id)
            patient_id = order.patient_id
            content = f'Order {order_id} delivered!'
            db.session.add(Message(sender_id=uid, receiver_id=patient_id, order_id=order_id, content=content, timestamp="now"))
            db.session.commit()
            flash('Order status updated!')
            return redirect(url_for('dashboard'))
        data.update({'dispatches': dispatches, 'routes': routes, 'messages': messages})
    return render_template("dashboard.html", role=role, data=data)

@app.route('/api/route/<int:order_id>')
def api_route(order_id):
    dispatch = Dispatch.query.filter_by(order_id=order_id).first()
    if not dispatch: return jsonify({})
    order = Order.query.get(order_id)
    pharmacy = User.query.get(order.pharmacy_id)
    patient = User.query.get(order.patient_id)
    pickup = TN_LOC_COORDS.get(pharmacy.location, TN_LOC_COORDS["Chennai"])
    delivery = TN_LOC_COORDS.get(patient.location, TN_LOC_COORDS["Madurai"])
    dist = "450km" if pharmacy.location != patient.location else "8km"
    est_time = "1hr" if pharmacy.location != patient.location else "10min"
    return jsonify({'pickup': pickup, 'delivery': delivery, 'polyline': [pickup, delivery], 'distance': dist, 'time': est_time})

@app.route('/logout')
def logout():
    session.clear()
    return redirect(url_for('login'))

if __name__ == "__main__":
    init_db()
    app.run(debug=True)
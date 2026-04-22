from flask import Flask,request,redirect,url_for,render_template,flash,session,send_file
from flask_session import Session
from otp import genotp
import flask_excel as excel
from cmail import send_mail
from stoken import endata,dndata
from io import BytesIO
from flask import jsonify
import re
import mimetypes
import mysql.connector
mydb=mysql.connector.connect(user='root',host='localhost',password='VSupriya@23!',db='snmdb')
app=Flask(__name__)
excel.init_excel(app)
app.config['SESSION_TYPE']='filesystem'
app.secret_key=b'\xb0\xe3Ot\xa4'
Session(app)
@app.route('/')
def home():
    return render_template('index.html')
@app.route('/register',methods=['GET','POST'])
def register():
    if request.method=='POST':
        username=request.form['username']
        useremail=request.form['useremail']
        userpassword=request.form['userpassword']
        try:
            cursor=mydb.cursor(buffered=True)
            cursor.execute('select count(*) from userdata where useremail=%s',[useremail])
            email_count=cursor.fetchone() #(1,) or (0,)
            if email_count[0]==0:
                gotp=genotp()
                userdata={'username':username,'useremail':useremail,'userpassword':userpassword,'server_otp':gotp}
                subject='OTP Verification for SNM APP'
                body=f'Use the given otp for verify {gotp}'
                send_mail(to=useremail,subject=subject,body=body)
                flash('OTP has been sent to given email.')
                return redirect(url_for('otpverify',server_data=endata(data=userdata)))
            elif email_count[0]==1:
                flash('user already existed')
                return redirect(url_for('register'))
        except Exception as e:
            print(e)
            flash('Could not verify user email')
            return redirect(url_for('register'))   
    return render_template('register.html')
@app.route('/otpverify/<server_data>',methods=['GET','POST'])       
def otpverify(server_data):
    if request.method=='POST':
        user_otp=request.form['otp']
        try:
            de_userdata=dndata(server_data) #dict
        except Exception as e:
            print(e)
            flash('Could not verify user datails')
            return redirect(url_for('register'))
        else:
            if user_otp==de_userdata['server_otp']:
                try:
                    cursor=mydb.cursor()
                    cursor.execute('insert into userdata(username,useremail,userpassword)values(%s,%s,%s)',[de_userdata['username'],de_userdata['useremail'],de_userdata['userpassword']])
                    mydb.commit()#to save db permanently use commit so data will save
                    cursor.close()
                except Exception as e:
                    print(e)
                    flash('could not store user details')
                    return redirect(url_for('register'))
                else:
                    flash('User details stored successfully')
                    return 'login'
            else:
                flash('OTP was wrong')
    return render_template('otp.html')
@app.route('/login',methods=['GET','POST'])
def login():
    if request.method=='POST':
        login_useremail=request.form['useremail']
        login_password=request.form['userpassword']
        try:
            cursor=mydb.cursor(buffered=True)
            cursor.execute('select count(*) from userdata where useremail=%s',[login_useremail])
            email_count=cursor.fetchone()
            if email_count[0]==1:
                cursor.execute('select userpassword from userdata where useremail=%s',[login_useremail])
                stored_password=cursor.fetchone()[0]#'123'
                if stored_password==login_password:
                    session['user']=login_useremail
                    return redirect(url_for('dashboard'))
                else:
                    flash('Invalid password')
                    return redirect(url_for('login'))
            elif email_count[0]==0:
                flash('user not found')
                return redirect(url_for('login'))
        except Exception as e:
            print(e)
            flash('Could not verify user login')
            return redirect(url_for('login'))
    return render_template('login.html')
@app.route('/dashboard')
def dashboard():
    if session.get('user'):
        return render_template('dashboard.html')
    else:
        flash('to get dashboard pls login')
        return redirect(url_for('login'))
@app.route('/addnotes',methods=['GET','POST'])
def addnotes():
    if session.get('user'):
        if request.method=='POST':
            notes_title=request.form['title']
            notes_content=request.form['content']
            try:
                cursor=mydb.cursor(buffered=True)
                cursor.execute('select user_id from userdata where useremail=%s',[session.get('user')])
                added_by=cursor.fetchone()[0] #(1,)
                cursor.execute('insert into notesdata(notes_title,notes_content,user_id)values(%s,%s,%s)',[notes_title,notes_content,added_by])
                mydb.commit()
                cursor.close()
            except Exception as e:
                print(e)
                flash('Could not store notes datails')
                return redirect(url_for('addnotes'))
            else:
                flash('notes added successfully')
        return render_template('addnotes.html')
    else:
        flash('please login')
        return redirect(url_for('login'))
@app.route('/viewallnotes')
def viewallnotes():
    if session.get('user'):
        cursor = mydb.cursor(dictionary=True)
        cursor.execute(
            'SELECT user_id FROM userdata WHERE useremail=%s',
            [session.get('user')]
        )
        user = cursor.fetchone()
        notes = []
        if user:
            cursor.execute(
                'SELECT n_id, notes_title, notes_content, created_at FROM notesdata WHERE user_id=%s',
                [user['user_id']]
            )
            notes = cursor.fetchall()
        cursor.close()
        return render_template('viewallnotes.html', notes=notes)
    else:
        flash('Please login first')
        return redirect(url_for('login'))

@app.route('/viewnote/<int:note_id>')
def viewnote(note_id):
    if session.get('user'):
        try:
            cursor = mydb.cursor(dictionary=True)
            cursor.execute(
                'SELECT n_id, notes_title, notes_content, created_at FROM notesdata WHERE n_id=%s',
                [note_id]
            )
            note = cursor.fetchone()
            cursor.close()
        except Exception as e:
            print(e)
            flash('Could not fetch note')
            return redirect(url_for('viewallnotes'))
        else:
            return render_template('viewnote.html', note=note)
    else:
        flash('Please login first')
        return redirect(url_for('login'))
@app.route('/updatenote/<int:note_id>', methods=['GET','POST'])
def updatenote(note_id):
    if session.get('user'):
        if request.method == 'POST':
            new_title = request.form['title']
            new_content = request.form['content']
            try:
                cursor = mydb.cursor()
                cursor.execute(
                    'UPDATE notesdata SET notes_title=%s, notes_content=%s WHERE n_id=%s',
                    [new_title, new_content, note_id]
                )
                mydb.commit()
                cursor.close()
                flash('Note updated successfully')
                return redirect(url_for('viewallnotes'))
            except Exception as e:
                print(e)
                flash('Could not update note')
                return redirect(url_for('viewallnotes'))
        else:
            # GET request: fetch note to prefill form
            cursor = mydb.cursor(dictionary=True)
            cursor.execute('SELECT * FROM notesdata WHERE n_id=%s', [note_id])
            note = cursor.fetchone()
            cursor.close()
            return render_template('updatenote.html', note=note)
    else:
        flash('Please login')
        return redirect(url_for('login'))


@app.route('/deletenote/<int:note_id>')
def deletenote(note_id):
    if session.get('user'):
        try:
            cursor = mydb.cursor()
            cursor.execute('DELETE FROM notesdata WHERE n_id=%s', [note_id])
            mydb.commit()
            cursor.close()
            flash('Note deleted successfully')
        except Exception as e:
            print(e)
            flash('Could not delete note')
        return redirect(url_for('viewallnotes'))
    else:
        flash('Please login')
        return redirect(url_for('login'))
@app.route('/fileupload',methods=['GET','POST'])
def fileupload():
    if session.get('user'):
        if request.method == 'POST':
            filedata=request.files['file']
            fname = filedata.filename
            fdata = filedata.read()
            try:
                cursor = mydb.cursor(buffered=True)
                cursor.execute('select user_id from userdata where useremail=%s',[session.get('user')])
                added_by=cursor.fetchone()[0]
                cursor.execute('insert into filesdata(filename,filedata,user_id) values(%s,%s,%s)',[fname,fdata,added_by])
                mydb.commit()
                cursor.close()
            except Exception as e:
                print(e)
                flash('Could not store file details')
                return redirect(url_for('fileupload'))
            else:
                flash('file uploaded successfully')
                return redirect(url_for('fileupload'))    
        return render_template('fileupload.html')
    else:
        flash('pls login to upload a file')
        return redirect(url_for('login'))

@app.route('/viewallfiles')
def viewallfiles():
    if session.get('user'):
        cursor = mydb.cursor(dictionary=True)
        cursor.execute(
            'SELECT user_id FROM userdata WHERE useremail=%s',
            [session.get('user')]
        )
        user = cursor.fetchone()
        files = []
        if user:
            cursor.execute(
                'SELECT f_id, filename, created_at FROM filesdata WHERE user_id=%s',
                [user['user_id']]
            )
            files = cursor.fetchall()
            print(files)
        cursor.close()
        return render_template('viewallfiles.html', files=files)
    else:
        flash('Please login first')
        return redirect(url_for('login'))

@app.route('/viewfile/<fid>')
def viewfile(fid):
    if session.get('user'):
        try:
            cursor = mydb.cursor(buffered=True)
            cursor.execute(
                'SELECT user_id from userdata where useremail=%s',[session.get('user')]
            )
            added_by = cursor.fetchone()[0]
            cursor.execute(
                'select f_id, filename, filedata, created_at from filesdata where user_id=%s and f_id=%s',
                [added_by, fid]
            )
            filedata = cursor.fetchone()
            cursor.close()
        except Exception as e:
            print(e)
            flash('Could not fetch file')
            return redirect(url_for('dashboard'))
        else:
            array_data = BytesIO(filedata[2])
            mime_type, _ = mimetypes.guess_type(filedata[1])  # detect type from filename
            return send_file(
                array_data,
                as_attachment=False,          # open inline if possible
                download_name=filedata[1],    # keep original filename
                mimetype=mime_type or "application/octet-stream"
            )
    else:
        flash('Please login first')
        return redirect(url_for('login'))
    
@app.route('/downloadfile/<int:fid>')
def downloadfile(fid):
    if session.get('user'):
        try:
            cursor = mydb.cursor(buffered=True)
            cursor.execute('SELECT user_id FROM userdata WHERE useremail=%s', [session.get('user')])
            added_by = cursor.fetchone()[0]
            cursor.execute(
                'SELECT f_id, filename, filedata FROM filesdata WHERE user_id=%s AND f_id=%s',
                [added_by, fid]
            )
            filedata = cursor.fetchone()
            cursor.close()
        except Exception as e:
            print(e)
            flash('Could not fetch file')
            return redirect(url_for('viewallfiles'))
        else:
            array_data = BytesIO(filedata[2])
            return send_file(array_data, as_attachment=True, download_name=filedata[1])
    else:
        flash('Please login first')
        return redirect(url_for('login'))
    
@app.route('/deletefile/<int:fid>')
def deletefile(fid):
    if session.get('user'):
        try:
            cursor = mydb.cursor()
            cursor.execute('DELETE FROM filesdata WHERE f_id=%s', [fid])
            mydb.commit()
            cursor.close()
            flash('File deleted successfully')
        except Exception as e:
            print(e)
            flash('Could not delete file')
        return redirect(url_for('viewallfiles'))
    else:
        flash('Please login first')
        return redirect(url_for('login'))
    
@app.route('/getexceldata')
def getexceldata():
    if session.get('user'):
        try:
            cursor=mydb.cursor(buffered=True)
            cursor.execute('select user_id from userdata where useremail=%s',[session.get('user')])
            added_by=cursor.fetchone()[0]
            cursor.execute("SELECT n_id, notes_title, notes_content, created_at ""FROM notesdata WHERE user_id=%s",[added_by])
            notes=cursor.fetchall()
            cursor.close()
        except Exception as e:
            print(e)
            flash('Could not fetchnotes details')
            return redirect(url_for('dashboard'))
        else:
            columns=['Notes_id','Notes_title','Notes_content','Created_at']
            array_data=[list(i) for i in notes]
            array_data.insert(0,columns)
            return excel.make_response_from_array(array_data,'xlsx',filename='excelfile')
    else:
        flash('pls login to viewall notes')
        return redirect(url_for('login'))
    
@app.route('/search', methods=["POST"])
def search():
    if session.get('user'):
        search_data = request.form['search_value'].strip()
        if search_data:  # ensure not empty
            try:
                cursor = mydb.cursor(dictionary=True)  # return dicts
                cursor.execute(
                    'SELECT user_id FROM userdata WHERE useremail=%s',
                    [session.get('user')]
                )
                added_by = cursor.fetchone()['user_id']

                cursor.execute(
                    "SELECT n_id, notes_title, notes_content, created_at "
                    "FROM notesdata "
                    "WHERE user_id=%s AND (notes_title LIKE %s OR notes_content LIKE %s OR created_at LIKE %s)",
                    [added_by, search_data+'%', search_data+'%', search_data+'%']
                )

                notes = cursor.fetchall()
                cursor.close()
            except Exception as e:
                print(e)
                flash('Could not fetch notes details')
                return redirect(url_for('dashboard'))
            else:
                return render_template('viewallnotes.html', notes=notes)
        else:
            flash('Invalid search data')
            return redirect(url_for('dashboard'))
    else:
        flash('Please login to search')
        return redirect(url_for('login'))
@app.route('/logout')
def logout():
    if session.get('user'):
        session.pop('user')
        return redirect(url_for('login'))
    else:
        flash('pls login to logout')
        return redirect(url_for('login'))
@app.route('/forgot',methods=['GET','POST'])
def forgot():
    if request.method=='POST':
        useremail=request.form['Email']
        try:
            cursor=mydb.cursor(buffered=True)
            cursor.execute('select count(*) from userdata where useremail=%s',[useremail])
            email_count=cursor.fetchone() #(1,) or (0,)
            if email_count[0]==1:
                subject='Resetlink for SNM APP'
                body = f'Use the given Link for password update {url_for('newpassword', data=endata(useremail), _external=True)}'                
                send_mail(to=useremail,subject=subject,body=body)
                flash('Resetlink has been sent to given email.')
                return redirect(url_for('forgot'))
            elif email_count[0]==0:
                flash('No user found')
                return redirect(url_for('forgot'))
        except Exception as e:
            print(e)
            flash('Could not verify user email')
            return redirect(url_for('forgot'))   
    return render_template('forgot.html')

@app.route('/newpassword/<data>', methods=['GET', 'PUT'])
def newpassword(data):
    if request.method == 'PUT':
        payload = request.get_json()
        npassword = payload.get('password')  # or 'new_password'
        if not npassword:
            return jsonify({"error": "Password missing"}), 400

        try:
            useremail = dndata(data)  # decode your token
            cursor = mydb.cursor(buffered=True)
            cursor.execute('SELECT count(*) FROM userdata WHERE useremail=%s', [useremail])
            email_count = cursor.fetchone()
            if email_count[0] == 1:
                cursor.execute('UPDATE userdata SET userpassword=%s WHERE useremail=%s', [npassword, useremail])
                mydb.commit()
                cursor.close()
                return jsonify({"message": "ok"}), 200
            else:
                return jsonify({"error": "No user found"}), 404
        except Exception as e:
            print(e)
            return jsonify({"error": "Could not update password"}), 500

    return render_template('newpassword.html', data=data)

app.run(debug=True,use_reloader=True)
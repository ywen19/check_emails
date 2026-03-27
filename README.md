# check_emails

The code is in master branch, in case u cannot find it.

In the tmp_*.py file, put some testing email addresses to raw_emails list, so this will convert the email list to csv.
Then execute email_detect.py.


For environment setup,
```
conda create -n email_verify python=3.10 -y
conda activate email_verify  
pip install aiosmtplib dnspython
```

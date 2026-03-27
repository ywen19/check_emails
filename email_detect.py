import asyncio
import aiosmtplib
import dns.asyncresolver
import random
import string
import csv
import os

# ================= 配置区 =================
INPUT_FILE = "emails.csv"
OUTPUT_FILE = "verified_results.csv"

# 注意：这里只需要填写域名，不要带 @ 符号！
# 比如你的邮箱是 admin@example.com，这里只写 example.com
SENDER_DOMAIN = "proton.me" 

CONCURRENCY = 5  # 降低并发，对学校服务器更友好
# ==========================================

class EmailVerifier:
    def __init__(self):
        self.cache_catch_all = {}
        self.resolver = dns.asyncresolver.Resolver()
        self.semaphore = asyncio.Semaphore(CONCURRENCY)

    async def get_mx(self, domain):
        try:
            answers = await self.resolver.resolve(domain, 'MX')
            res = str(sorted(answers, key=lambda r: r.preference)[0].exchange)
            return res.rstrip('.')
        except Exception:
            return None

    async def smtp_handshake(self, smtp, email):
        # 1. EHLO
        try:
            await smtp.ehlo()
        except:
            await smtp.helo()

        # 2. MAIL FROM - 确保这里生成的格式是正确的：user@domain.com
        # 这里的 SENDER_DOMAIN 必须只是域名
        sender_addr = f"verify@{SENDER_DOMAIN}"
        await smtp.mail(sender_addr)

        # 3. RCPT TO
        code, msg = await smtp.rcpt(email)
        return code, msg

    async def is_catch_all(self, domain, mx):
        if domain in self.cache_catch_all:
            return self.cache_catch_all[domain]
        
        rand_addr = f"{''.join(random.choices(string.ascii_lowercase, k=15))}@{domain}"
        try:
            # Catch-all 探测增加超时容忍
            async with aiosmtplib.SMTP(hostname=mx, port=25, timeout=15) as smtp:
                code, _ = await self.smtp_handshake(smtp, rand_addr)
                is_ca = (code == 250)
                self.cache_catch_all[domain] = is_ca
                return is_ca
        except:
            return False

    async def verify_row(self, row):
        email = row.get('email', '').strip()
        if not email or '@' not in email:
            return {**row, "status": "INVALID", "details": "Format Error"}

        domain = email.split('@')[-1]
        
        async with self.semaphore:
            mx = await self.get_mx(domain)
            if not mx:
                return {**row, "status": "DNS_ERROR", "details": "No MX"}
            
            if await self.is_catch_all(domain, mx):
                return {**row, "status": "CATCH_ALL", "details": "Accepts all"}

            try:
                # 针对学校服务器，增加随机等待
                await asyncio.sleep(random.uniform(1.0, 3.0))
                
                async with aiosmtplib.SMTP(hostname=mx, port=25, timeout=25) as smtp:
                    code, msg = await smtp.rcpt(email) # 直接调用，aiosmtplib 会自动处理 ehlo/mail
                    # 如果自动处理失败，回退到手动握手：
                    code, msg = await self.smtp_handshake(smtp, email)
                    
                    if code == 250:
                        return {**row, "status": "EXIST", "details": f"{code}"}
                    elif code == 550:
                        return {**row, "status": "NOT_EXIST", "details": f"{code}"}
                    else:
                        return {**row, "status": "UNCERTAIN", "details": f"{code}"}

            except asyncio.TimeoutError:
                return {**row, "status": "TIMEOUT", "details": "Server Blocked/Timeout"}
            except Exception as e:
                return {**row, "status": "CONN_ERROR", "details": str(e).split('\n')[0]}

async def main():
    if not os.path.exists(INPUT_FILE):
        print(f"❌ 找不到 {INPUT_FILE}")
        return

    with open(INPUT_FILE, 'r', encoding='utf-8-sig') as f:
        reader = csv.DictReader(f)
        rows = list(reader)
        fieldnames = reader.fieldnames + ["status", "details"]

    print(f"🚀 开始验证 {len(rows)} 个地址...")
    verifier = EmailVerifier()
    tasks = [verifier.verify_row(row) for row in rows]
    
    with open(OUTPUT_FILE, 'w', newline='', encoding='utf-8-sig') as f:
        writer = csv.DictWriter(f, fieldnames=fieldnames)
        writer.writeheader()
        
        count = 0
        for coro in asyncio.as_completed(tasks):
            result = await coro
            writer.writerow(result)
            count += 1
            print(f"[{count}/{len(rows)}] {result['email']} -> {result['status']}")

if __name__ == "__main__":
    asyncio.run(main())
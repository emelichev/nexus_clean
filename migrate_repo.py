# -*- coding: utf-8 -*-
import urllib2
import json
import base64
import ssl
import traceback

try:
    ctx = ssl.create_default_context()
    ctx.check_hostname = False
    ctx.verify_mode = ssl.CERT_NONE
except AttributeError:
    ctx = None

# ==================== НАСТРОЙКИ СЕРВЕРОВ ====================

# ИСТОЧНИК (Старый Nexus)
SRC_NEXUS = "http://nexus.old.ru"
SRC_USER = "admin"
SRC_PASS = "changeme
SRC_REPO = "artifacts"

# ЦЕЛИ (Nexus, куда переносим данные)
TGT_NEXUS = "https://nexus.site.ru"
TGT_USER = "admin"
TGT_PASS = "changeme"
TGT_REPO = "artifacts"

# ============================================================

class PutRequest(urllib2.Request):
    def get_method(self):
        return 'PUT'

def make_request(url, method='GET', data=None, headers=None, auth=None):
    if isinstance(url, unicode):
        url = url.encode('utf-8')

    if headers is None:
        headers = {}

    if auth:
        user = auth[0].encode('utf-8') if isinstance(auth[0], unicode) else auth[0]
        password = auth[1].encode('utf-8') if isinstance(auth[1], unicode) else auth[1]
        auth_header = "Basic " + base64.b64encode(user + ":" + password).strip()
        headers["Authorization"] = auth_header

    if method == 'PUT':
        req = PutRequest(url, data=data, headers=headers)
    else:
        req = urllib2.Request(url, data=data, headers=headers)

    try:
        if ctx:
            response = urllib2.urlopen(req, context=ctx)
        else:
            response = urllib2.urlopen(req)
        return response.read(), response.code
    except urllib2.HTTPError as e:
        try:
            body = e.read()
        except Exception:
            body = "[Error reading response body]"
        return body, e.code
    except Exception as e:
        err_msg = "Network error details: %s\n%s" % (str(e), traceback.format_exc())
        return err_msg, 0

def migrate():
    token = None
    count = 0
    skipped = 0

    print "Checking target server credentials..."
    test_url = "%s/service/rest/v1/repositories" % TGT_NEXUS
    _, test_code = make_request(test_url, auth=(TGT_USER, TGT_PASS))
    if test_code == 401:
        print "[CRITICAL ERROR] Target credentials (TGT_USER/TGT_PASS) are invalid! Got HTTP 401."
        print "Please fix target credentials in settings and run again."
        return
    elif test_code != 200:
        print "[WARNING] Cannot verify target credentials. HTTP Code: %d" % test_code
    else:
        print "[OK] Target credentials verified successfully."

    print "Starting migration from %s (%s) to %s (%s)..." % (SRC_NEXUS, SRC_REPO, TGT_NEXUS, TGT_REPO)

    while True:
        url = "%s/service/rest/v1/assets?repository=%s" % (SRC_NEXUS, SRC_REPO)
        if token:
            url += "&continuationToken=%s" % token

        res_data, code = make_request(url, auth=(SRC_USER, SRC_PASS))
        if code != 200:
            print "Error fetching assets from source: HTTP %d" % code
            break

        data = json.loads(res_data)
        items = data.get("items", [])
        if not items:
            break

        for item in items:
            path = item.get("path")
            download_url = item.get("downloadUrl")

            # Пропускаем служебные файлы Maven и хэши
            if path.endswith((".md5", ".sha1", ".sha256", ".sha512", "maven-metadata.xml")):
                skipped += 1
                continue

            print "Migrating: %s" % path

            # Скачиваем файл
            content, code = make_request(download_url, auth=(SRC_USER, SRC_PASS))
            if code != 200:
                print "  [ERROR] Failed to download: HTTP %d" % code
                continue

            # Закачиваем файл (убираем двойной слэш)
            clean_path = path.lstrip('/')
            target_url = "%s/repository/%s/%s" % (TGT_NEXUS, TGT_REPO, clean_path)

            # ЯВНО ЗАДАЕМ CONTENT-TYPE В ЗАВИСИМОСТИ ОТ РАСШИРЕНИЯ
            headers = {}
            if clean_path.endswith(".pom"):
                headers["Content-Type"] = "application/xml"
            elif clean_path.endswith(".jar"):
                headers["Content-Type"] = "application/java-archive"
            else:
                headers["Content-Type"] = "application/octet-stream"

            res_body, upload_code = make_request(target_url, method='PUT', data=content, headers=headers, auth=(TGT_USER, TGT_PASS))

            if upload_code in (200, 201):
                print "  [OK] Uploaded"
                count += 1
            else:
                print "  [ERROR] Upload failed: HTTP %d" % upload_code
                if res_body:
                    print "  [Response Body]: %s" % res_body[:1000].strip()
                else:
                    print "  [Response Body]: (EMPTY RESPONSE FROM SERVER)"

        token = data.get("continuationToken")
        if not token:
            break

    print "\n=========================================="
    print "Migration completed!"
    print "Successfully migrated: %d assets" % count
    print "Skipped metadata/hashes: %d assets" % skipped
    print "=========================================="

if __name__ == "__main__":
    migrate()

"""
Google Drive 认证模块
"""
import os
from google.oauth2.credentials import Credentials
from google_auth_oauthlib.flow import InstalledAppFlow
from google.auth.transport.requests import Request
from googleapiclient.discovery import build

SCOPES = ['https://www.googleapis.com/auth/drive']

def get_drive_service(credentials_path: str = 'credentials.json',
                      token_path: str = 'token.json'):
    """
    获取 Google Drive 服务实例

    Args:
        credentials_path: OAuth 客户端凭据文件路径
        token_path: 保存的令牌文件路径

    Returns:
        Google Drive API 服务实例
    """
    creds = None

    # 检查是否有已保存的令牌
    if os.path.exists(token_path):
        creds = Credentials.from_authorized_user_file(token_path, SCOPES)

    # 如果没有有效凭据，进行授权
    if not creds or not creds.valid:
        if creds and creds.expired and creds.refresh_token:
            creds.refresh(Request())
        else:
            if not os.path.exists(credentials_path):
                raise FileNotFoundError(
                    f"找不到凭据文件: {credentials_path}\n"
                    "请从 Google Cloud Console 下载 OAuth 客户端凭据"
                )
            flow = InstalledAppFlow.from_client_secrets_file(
                credentials_path, SCOPES,
                redirect_uri='urn:ietf:wg:oauth:2.0:oob'
            )
            # 服务器授权：打印URL，手动访问后输入授权码
            auth_url, _ = flow.authorization_url()
            print(f"\n请在浏览器中打开以下链接进行授权:\n{auth_url}\n")
            code = input("输入授权码: ")
            flow.fetch_token(code=code)
            creds = flow.credentials

        # 保存令牌供下次使用
        with open(token_path, 'w') as token:
            token.write(creds.to_json())

    return build('drive', 'v3', credentials=creds)

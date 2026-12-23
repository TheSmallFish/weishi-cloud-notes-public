import { common } from '@kit.AbilityKit';
import { camera, cameraPicker } from '@kit.CameraKit';
import { deviceInfo, pasteboard } from '@kit.BasicServicesKit';
import { fileIo, picker } from '@kit.CoreFileKit';
import { http } from '@kit.NetworkKit';
import { webview } from '@kit.ArkWeb';
import { normalizeApiOrigin } from '../config/RuntimeConfig';
import { FeedbackLine } from './FeedbackLine';
import { remindersEnabled, toggleReminders } from '../cards/DesktopSync';
import { NoticeTimer } from './NoticeTimer';

const WIDTH: string = '100%';
const WORKSPACE_PATH: string = '/workspace';
const DESKTOP_DEVICE_TYPE: string = '2in1';
const DESKTOP_QUERY: string = deviceInfo.deviceType === DESKTOP_DEVICE_TYPE ? '&device=desktop' : '';
const ACCOUNT_ACTION_QUERY: string = '?embedded=1&native_action=';
const FEEDBACK_INSET: number = 12;
const FEEDBACK_TOP: number = 64;
const FEEDBACK_MAX_WIDTH: number = 560;

export enum WorkspaceAccountAction {
  SessionExpired = 'session-expired',
  SignedOut = 'signed-out',
  ChangePassword = 'change-password',
  SwitchRole = 'switch-role',
}
const DOWNLOAD_TIMEOUT_MS: number = 15000;
// HttpRequest response buffer cap at the compatible SDK level.
const DOWNLOAD_BUFFER_BYTES: number = 50 * 1024 * 1024;
const DISPOSITION_NAME: string = "filename*=UTF-8''";

function exportAddress(address: string): boolean {
  const path = address.split('?')[0];
  return path.endsWith('.csv') || path.endsWith('.pdf') || path.endsWith('.svg') ||
    path.endsWith('/imports/template') || path.includes('/api/labs/materials/');
}

function downloadName(headers: Object, address: string): string {
  const values = headers as Record<string, string>;
  const header = values['content-disposition'] ?? values['Content-Disposition'] ?? '';
  const index = header.indexOf(DISPOSITION_NAME);
  if (index >= 0) {
    return decodeURIComponent(header.substring(index + DISPOSITION_NAME.length).split(';')[0]);
  }
  const parts = address.split('?')[0].split('/');
  return parts[parts.length - 1];
}

@Component
export struct WorkspaceWeb {
  @StorageLink('labEntry') @Watch('sendEntry') pending: string = '';
  private changingReminders: boolean = false;

  private sendEntry(): void {
    if (!this.workspaceLoaded || !this.pending) return;
    const entry = this.pending;
    this.pending = '';
    this.sendEvent('labEntry', entry);
  }

  private sendEvent(key: string, value: string): void {
    try {
      const origin = normalizeApiOrigin(this.address);
      if (!origin || this.controller.getUrl().split('?')[0] !== origin + WORKSPACE_PATH) return;
      // The document may finish loading before Vue obtains the session.
      this.controller.runJavaScript('window.' + key + '=' + JSON.stringify(value) +
        ';window.dispatchEvent(new Event("' + key + '"))').catch(() => {});
    } catch {
      // The workspace can close while the permission dialog is open.
    }
  }

  private async changeReminders(): Promise<void> {
    if (this.changingReminders) return;
    this.changingReminders = true;
    try {
      const enabled = await toggleReminders(this.getUIContext().getHostContext() as common.UIAbilityContext);
      this.sendEvent('labReminders', enabled ? 'on' : 'off');
      this.showFeedback(enabled ? $r('app.string.notice_enabled') : $r('app.string.notice_disabled'), false);
    } catch {
      this.showFeedback($r('app.string.notice_denied'), true);
    } finally {
      this.changingReminders = false;
    }
  }

  @Prop address: string = '';
  @Prop query: string = '';
  @Prop token: string = '';
  @Prop loginName: string = '';
  controller: webview.WebviewController = new webview.WebviewController();
  onAccountAction: (action: WorkspaceAccountAction) => void = () => {};
  @State message: Resource | null = null;
  @State feedbackError: boolean = false;
  @State workspaceLoaded: boolean = false;
  @State loadError: Resource | null = null;
  private noticeTimer: NoticeTimer = new NoticeTimer();
  private exporting: boolean = false;
  private cameraError: boolean = false;

  aboutToAppear(): void {
    this.noticeTimer.start();
  }

  aboutToDisappear(): void {
    this.noticeTimer.stop();
  }

  private clearFeedback(): void {
    this.noticeTimer.clear();
    this.message = null;
    this.cameraError = false;
  }

  private showFeedback(text: Resource, error: boolean, cameraError: boolean = false): void {
    this.noticeTimer.clear();
    this.message = text;
    this.cameraError = cameraError;
    this.feedbackError = error;
    if (!error) this.noticeTimer.schedule(() => { this.message = null; });
  }

  private loadWorkspace(): void {
    this.loadError = null;
    const origin = normalizeApiOrigin(this.address);
    if (origin === undefined) {
      this.loadError = $r('app.string.connection_failed');
      return;
    }
    try {
      this.controller.loadUrl(origin + WORKSPACE_PATH + '?' + this.query + DESKTOP_QUERY,
        [{ headerKey: 'Authorization', headerValue: 'Bearer ' + this.token }]);
    } catch {
      this.loadError = $r('app.string.connection_failed');
    }
  }

  private showPageError(text: Resource): void {
    if (this.workspaceLoaded) this.showFeedback(text, true);
    else this.loadError = text;
  }

  private handleAccountAction(action: string): void {
    switch (action) {
      case 'toggle-reminders':
        this.changeReminders();
        break;
      case 'copy-account':
        try {
          pasteboard.getSystemPasteboard().setDataSync(
            pasteboard.createData(pasteboard.MIMETYPE_TEXT_PLAIN, this.loginName));
          this.showFeedback($r('app.string.profile_copy_done'), false);
        } catch {
          this.showFeedback($r('app.string.profile_copy_failed'), true);
        }
        break;
      case WorkspaceAccountAction.SessionExpired:
      case WorkspaceAccountAction.SignedOut:
      case WorkspaceAccountAction.ChangePassword:
      case WorkspaceAccountAction.SwitchRole:
        this.onAccountAction(action as WorkspaceAccountAction);
        break;
    }
  }

  private async saveFile(address: string): Promise<void> {
    if (this.exporting) return;
    this.exporting = true;
    this.clearFeedback();
    this.message = $r('app.string.workspace_file_loading');
    this.feedbackError = false;
    const request = http.createHttp();
    try {
      const response = await request.request(address, {
        method: http.RequestMethod.GET, header: { 'Authorization': 'Bearer ' + this.token },
        expectDataType: http.HttpDataType.ARRAY_BUFFER, usingCache: false, maxLimit: DOWNLOAD_BUFFER_BYTES,
        connectTimeout: DOWNLOAD_TIMEOUT_MS, readTimeout: DOWNLOAD_TIMEOUT_MS
      });
      if (response.responseCode === http.ResponseCode.UNAUTHORIZED) {
        this.onAccountAction(WorkspaceAccountAction.SessionExpired);
        return;
      }
      if (response.responseCode !== http.ResponseCode.OK || !(response.result instanceof ArrayBuffer)) {
        const denied = response.responseCode === http.ResponseCode.FORBIDDEN;
        this.showFeedback(denied ? $r('app.string.workspace_file_denied') : $r('app.string.workspace_file_failed'), true);
        return;
      }
      const context = this.getUIContext().getHostContext() as common.UIAbilityContext;
      const options = new picker.DocumentSaveOptions();
      options.newFileNames = [downloadName(response.header, address)];
      const uris = await new picker.DocumentViewPicker(context).save(options);
      if (!uris.length) {
        this.clearFeedback();
        return;
      }
      const file = await fileIo.open(uris[0], fileIo.OpenMode.WRITE_ONLY | fileIo.OpenMode.CREATE | fileIo.OpenMode.TRUNC);
      try {
        const written = await fileIo.write(file.fd, response.result);
        if (written === response.result.byteLength) {
          this.showFeedback($r('app.string.workspace_file_saved'), false);
        } else {
          this.showFeedback($r('app.string.workspace_file_failed'), true);
        }
      } finally {
        await fileIo.close(file);
      }
    } catch {
      this.showFeedback($r('app.string.workspace_file_failed'), true);
    } finally {
      request.destroy();
      this.exporting = false;
    }
  }

  private async capture(event: OnShowFileSelectorEvent): Promise<void> {
    this.clearFeedback();
    try {
      const context = this.getUIContext().getHostContext() as common.UIAbilityContext;
      const result = await cameraPicker.pick(context, [cameraPicker.PickerMediaType.PHOTO], {
        cameraPosition: camera.CameraPosition.CAMERA_POSITION_BACK
      });
      event.result.handleFileList(result.resultCode === 0 && result.resultUri ? [result.resultUri] : []);
    } catch {
      this.showFeedback($r('app.string.workspace_camera_failed'), true, true);
      event.result.handleFileList([]);
    }
  }

  build() {
    Stack({ alignContent: Alignment.Top }) {
      Web({ src: '', controller: this.controller })
        .width(WIDTH).height(WIDTH)
        .javaScriptAccess(true).domStorageAccess(true)
        .onControllerAttached(() => { this.loadWorkspace(); })
        .onPageEnd((event) => {
          const origin = normalizeApiOrigin(this.address);
          if (origin !== undefined && !this.workspaceLoaded && this.loadError === null &&
            event.url.split('?')[0] === origin + WORKSPACE_PATH) {
            this.workspaceLoaded = true;
            this.controller.clearHistory();
            this.sendEntry();
            const context = this.getUIContext().getHostContext() as common.UIAbilityContext;
            this.sendEvent('labReminders', remindersEnabled(context) ? 'on' : 'off');
          }
        })
        .onErrorReceive((event) => {
          if (event.request.isMainFrame()) this.showPageError($r('app.string.connection_failed'));
        })
        .onHttpErrorReceive((event) => {
          if (!event.request.isMainFrame()) return;
          const origin = normalizeApiOrigin(this.address);
          if (origin === undefined || event.request.getRequestUrl().split('?')[0] !== origin + WORKSPACE_PATH) return;
          if (event.response.getResponseCode() === http.ResponseCode.UNAUTHORIZED) {
            this.onAccountAction(WorkspaceAccountAction.SessionExpired);
          } else {
            this.showPageError($r('app.string.request_failed'));
          }
        })
        .onLoadIntercept((event) => {
          const target = event.data.getRequestUrl();
          const origin = normalizeApiOrigin(this.address);
          if (origin === undefined || !target.startsWith(origin + '/')) return true;
          if (event.data.isMainFrame()) {
            const actionPrefix = origin + WORKSPACE_PATH + ACCOUNT_ACTION_QUERY;
            if (target.startsWith(actionPrefix)) {
              this.handleAccountAction(target.substring(actionPrefix.length));
              return true;
            }
            if (target.startsWith(origin + '/api/labs/') && exportAddress(target)) {
              this.saveFile(target);
              return true;
            }
          }
          return false;
        })
        .onShowFileSelector((event) => {
          if (event.fileSelector.isCapture()) {
            this.capture(event);
            return true;
          }
          if (this.cameraError) this.clearFeedback();
          return false;
        })
      if (!this.workspaceLoaded) {
        Column({ space: FEEDBACK_INSET }) {
          Text(this.loadError ?? $r('app.string.workspace_loading')).fontColor($r('app.color.account_ink'))
          if (this.loadError !== null) {
            Button($r('app.string.workspace_retry')).backgroundColor($r('app.color.account_blue'))
              .onClick(() => { this.loadWorkspace(); })
          }
        }.width(WIDTH).height(WIDTH).justifyContent(FlexAlign.Center).backgroundColor($r('app.color.account_canvas'))
      }
      if (this.message !== null) {
        Column() {
          FeedbackLine({ message: this.message, error: this.feedbackError, onDismiss: () => { this.clearFeedback(); } })
        }.width(WIDTH).constraintSize({ maxWidth: FEEDBACK_MAX_WIDTH })
          .padding(FEEDBACK_INSET).margin({ top: FEEDBACK_TOP })
      }
    }.width(WIDTH).height(WIDTH)
  }
}

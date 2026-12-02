import { common } from '@kit.AbilityKit';
import { camera, cameraPicker } from '@kit.CameraKit';
import { pasteboard } from '@kit.BasicServicesKit';
import { fileIo, picker } from '@kit.CoreFileKit';
import { http } from '@kit.NetworkKit';
import { webview } from '@kit.ArkWeb';
import { normalizeApiOrigin } from '../config/RuntimeConfig';
import { FeedbackLine } from './FeedbackLine';
import { NoticeTimer } from './NoticeTimer';

const WIDTH: string = '100%';
const WORKSPACE_PATH: string = '/workspace';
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
  @Prop address: string = '';
  @Prop query: string = '';
  @Prop token: string = '';
  @Prop loginName: string = '';
  controller: webview.WebviewController = new webview.WebviewController();
  onAccountAction: (action: WorkspaceAccountAction) => void = () => {};
  @State message: Resource | null = null;
  @State feedbackError: boolean = false;
  private noticeTimer: NoticeTimer = new NoticeTimer();
  private exporting: boolean = false;
  private started: boolean = false;
  private workspaceLoaded: boolean = false;

  aboutToAppear(): void {
    this.noticeTimer.start();
  }

  aboutToDisappear(): void {
    this.noticeTimer.stop();
  }

  private clearFeedback(): void {
    this.noticeTimer.clear();
    this.message = null;
  }

  private showFeedback(text: Resource, error: boolean): void {
    this.noticeTimer.clear();
    this.message = text;
    this.feedbackError = error;
    if (!error) this.noticeTimer.schedule(() => { this.message = null; });
  }

  private handleAccountAction(action: string): void {
    switch (action) {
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
        expectDataType: http.HttpDataType.ARRAY_BUFFER, usingCache: false,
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
      this.showFeedback($r('app.string.workspace_camera_failed'), true);
      event.result.handleFileList([]);
    }
  }

  build() {
    Stack({ alignContent: Alignment.Top }) {
      Web({ src: $rawfile('workspace-loader.html'), controller: this.controller })
        .width(WIDTH).height(WIDTH)
        .javaScriptAccess(true).domStorageAccess(true)
        .onPageEnd((event) => {
          const origin = normalizeApiOrigin(this.address);
          if (origin === undefined) return;
          if (!this.started && event.url.endsWith('/workspace-loader.html')) {
            this.started = true;
            this.controller.loadUrl(origin + WORKSPACE_PATH + '?' + this.query,
              [{ headerKey: 'Authorization', headerValue: 'Bearer ' + this.token }]);
          } else if (!this.workspaceLoaded && event.url.split('?')[0] === origin + WORKSPACE_PATH) {
            this.workspaceLoaded = true;
            this.controller.clearHistory();
          }
        })
        .onErrorReceive((event) => {
          if (event.request.isMainFrame()) this.showFeedback($r('app.string.connection_failed'), true);
        })
        .onHttpErrorReceive((event) => {
          if (!event.request.isMainFrame()) return;
          const origin = normalizeApiOrigin(this.address);
          if (origin === undefined || event.request.getRequestUrl().split('?')[0] !== origin + WORKSPACE_PATH) return;
          if (event.response.getResponseCode() === http.ResponseCode.UNAUTHORIZED) {
            this.onAccountAction(WorkspaceAccountAction.SessionExpired);
          } else {
            this.showFeedback($r('app.string.request_failed'), true);
          }
        })
        .onLoadIntercept((event) => {
          const target = event.data.getRequestUrl();
          const origin = normalizeApiOrigin(this.address);
          if (!this.started && target.endsWith('/workspace-loader.html')) return false;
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
          return false;
        })
      if (this.message !== null) {
        Column() {
          FeedbackLine({ message: this.message, error: this.feedbackError, onDismiss: () => { this.clearFeedback(); } })
        }.width(WIDTH).constraintSize({ maxWidth: FEEDBACK_MAX_WIDTH })
          .padding(FEEDBACK_INSET).margin({ top: FEEDBACK_TOP })
      }
    }.width(WIDTH).height(WIDTH)
  }
}

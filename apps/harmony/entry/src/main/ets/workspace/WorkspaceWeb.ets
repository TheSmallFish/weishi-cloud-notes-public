import { common } from '@kit.AbilityKit';
import { camera, cameraPicker } from '@kit.CameraKit';
import { fileIo, picker } from '@kit.CoreFileKit';
import { http } from '@kit.NetworkKit';
import { webview } from '@kit.ArkWeb';
import { normalizeApiOrigin } from '../config/RuntimeConfig';
import { FeedbackLine } from './FeedbackLine';
import { NoticeTimer } from './NoticeTimer';

const WIDTH: string = '100%';
const DOWNLOAD_TIMEOUT_MS: number = 15000;
// Response buffer cap for HttpRequest.request at the app's compatible SDK level.
const DOWNLOAD_BUFFER_BYTES: number = 50 * 1024 * 1024;
const SESSION_EXPIRED_PATH: string = '/workspace?embedded=1&native_action=session-expired';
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
  onExpired: () => void = () => {};
  @State message: Resource | null = null;
  @State feedbackError: boolean = false;
  private noticeTimer: NoticeTimer = new NoticeTimer();
  private controller: webview.WebviewController = new webview.WebviewController();
  private exporting: boolean = false;
  private started: boolean = false;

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
        this.onExpired();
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
    Column() {
      if (this.message !== null) {
        FeedbackLine({ message: this.message, error: this.feedbackError, onDismiss: () => { this.clearFeedback(); } })
      }
      Web({ src: $rawfile('workspace-loader.html'), controller: this.controller })
        .width(WIDTH).layoutWeight(1)
        .javaScriptAccess(true).domStorageAccess(true)
        .onPageEnd((event) => {
          if (this.started || !event.url.endsWith('/workspace-loader.html')) return;
          this.started = true;
          const origin = normalizeApiOrigin(this.address);
          if (origin !== undefined) {
            this.controller.loadUrl(origin + '/workspace?' + this.query,
              [{ headerKey: 'Authorization', headerValue: 'Bearer ' + this.token }]);
          }
        })
        .onErrorReceive((event) => {
          if (event.request.isMainFrame()) this.showFeedback($r('app.string.connection_failed'), true);
        })
        .onHttpErrorReceive((event) => {
          if (!event.request.isMainFrame()) return;
          const origin = normalizeApiOrigin(this.address);
          const address = event.request.getRequestUrl().split('?')[0];
          if (origin === undefined || address !== origin + '/workspace') return;
          if (event.response.getResponseCode() === http.ResponseCode.UNAUTHORIZED) {
            this.onExpired();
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
            if (target === origin + SESSION_EXPIRED_PATH) {
              this.onExpired();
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
    }.width(WIDTH).height(WIDTH)
  }
}

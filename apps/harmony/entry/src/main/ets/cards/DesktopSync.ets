import { common, wantAgent } from '@kit.AbilityKit';
import { notificationManager } from '@kit.NotificationKit';
import { http } from '@kit.NetworkKit';
import { requestApi } from '../network/ApiClient';
import { displayCards, hasCards, settings, Snapshot } from './CardStore';
import { cardFor, inbox, Overview } from './Overview';

const SYNC_MS = 60000;
const REMINDER_ID = 701;
const OPT_IN = 'courseReminders';

export function remindersEnabled(context: common.Context): boolean {
  return settings(context).getSync(OPT_IN, false) as boolean;
}

function dismiss(): void {
  try {
    notificationManager.cancel(REMINDER_ID).catch(() => {});
  } catch {
    // Clearing a missing reminder must never block sign-out.
  }
}

export async function toggleReminders(context: common.UIAbilityContext): Promise<boolean> {
  const enabled = !remindersEnabled(context);
  if (enabled && !(await notificationManager.isNotificationEnabled())) {
    await notificationManager.requestEnableNotification(context);
    if (!(await notificationManager.isNotificationEnabled())) throw new Error('Notifications disabled');
  }
  const store = settings(context);
  store.putSync(OPT_IN, enabled);
  await store.flush();
  if (!enabled) dismiss();
  return enabled;
}

export class DesktopSync {
  private timer: number = -1;
  private generation: number = 0;
  private lastId: number = -1;
  private fetching: boolean = false;

  private context: common.UIAbilityContext;
  private origin: string;
  private token: string;
  private role: string;
  private expired: () => void;

  constructor(context: common.UIAbilityContext, origin: string, token: string, role: string, expired: () => void) {
    this.context = context;
    this.origin = origin;
    this.token = token;
    this.role = role;
    this.expired = expired;
  }

  resume(): void {
    if (this.timer >= 0) return;
    this.refresh();
    this.timer = setInterval(() => {
      this.refresh(true);
    }, SYNC_MS);
  }

  pause(): void {
    if (this.timer >= 0) clearInterval(this.timer);
    this.timer = -1;
    this.refresh();
  }

  stop(): void {
    this.generation++;
    this.token = '';
    if (this.timer >= 0) clearInterval(this.timer);
    this.timer = -1;
    displayCards(this.context, new Snapshot());
    dismiss();
  }

  private async refresh(periodic: boolean = false): Promise<void> {
    if (!this.token || this.fetching) return;
    const generation = this.generation;
    this.fetching = true;
    try {
      if (periodic && !hasCards(this.context) && !remindersEnabled(this.context)) return;
      const result = await requestApi(this.origin, '/api/labs/dashboard/' + this.role + '?preview_size=1',
        http.RequestMethod.GET, this.token);
      if (generation !== this.generation) return;
      if (result.error === 'SESSION_EXPIRED') {
        this.expired();
        return;
      }
      if (result.error) {
        const offline = new Snapshot();
        offline.detail = '待办未同步，点击查看';
        displayCards(this.context, offline);
        return;
      }
      const data = JSON.parse(result.data) as Overview;
      displayCards(this.context, cardFor(this.role, data));
      if (this.role === 'admin') return;
      const latest = data.notices[0]?.id ?? 0;
      const prior = this.lastId;
      this.lastId = Math.max(latest, prior);
      if (!data.unread) dismiss();
      if (prior < 0 || !data.notices.some(n => n.id > prior && !n.read) || !remindersEnabled(this.context)) return;
      await this.notify(generation);
    } catch {
      // A notification permission change must not interrupt the course workflow.
    } finally {
      this.fetching = false;
    }
  }

  private async notify(generation: number): Promise<void> {
    if (!await notificationManager.isNotificationEnabled()) return;
    const agent = await wantAgent.getWantAgent({
      wants: [{ bundleName: this.context.abilityInfo.bundleName, abilityName: 'EntryAbility',
        parameters: { labEntry: inbox(this.role) } }],
      operationType: wantAgent.OperationType.START_ABILITY,
      requestCode: REMINDER_ID,
      wantAgentFlags: [wantAgent.WantAgentFlags.UPDATE_PRESENT_FLAG]
    });
    if (generation !== this.generation || !remindersEnabled(this.context)) return;
    await notificationManager.publish({
      id: REMINDER_ID, wantAgent: agent,
      content: {
        notificationContentType: notificationManager.ContentType.NOTIFICATION_CONTENT_BASIC_TEXT,
        normal: { title: '唯实云记', text: '有新的课程消息，点击查看' }
      }
    });
    if (generation !== this.generation || !remindersEnabled(this.context)) dismiss();
  }
}

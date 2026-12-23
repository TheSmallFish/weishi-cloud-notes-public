import { formBindingData, formProvider } from '@kit.FormKit';
import { common } from '@kit.AbilityKit';
import { preferences } from '@kit.ArkData';

export class Snapshot {
  heading: string = '实验待办';
  task: string = '打开工作台';
  detail: string = '登录后查看待办';
  secondary: string = '课程与实验';
  updated: string = '唯实云记';
  target: string = 'dashboard';
  shortcut: string = 'dashboard';
}

const STORE = 'labCards';
const IDS = 'instances';
let current = new Snapshot();
let writes: Promise<void> = Promise.resolve();

export function settings(context: common.Context): preferences.Preferences {
  return preferences.getPreferencesSync(context, { name: STORE });
}

export function hasCards(context: common.Context): boolean {
  return instances(context).length > 0;
}

function instances(context: common.Context): string[] {
  return settings(context).getSync(IDS, []) as string[];
}

export function trackCard(context: common.Context, id: string, wide?: boolean): void {
  const store = settings(context);
  const ids = instances(context).filter((value: string) => value !== id);
  if (wide !== undefined) {
    ids.push(id);
    store.putSync(id, wide);
  } else {
    store.deleteSync(id);
  }
  store.putSync(IDS, ids);
  store.flush().catch(() => {});
}

export function binding(context: common.Context, id: string): formBindingData.FormBindingData {
  const wide = settings(context).getSync(id, false) as boolean;
  return formBindingData.createFormBindingData({
    heading: current.heading, task: current.task, detail: current.detail,
    secondary: current.secondary, updated: current.updated, wide: wide,
    target: current.target, shortcut: current.shortcut
  });
}

export function refreshCard(context: common.Context, id: string): Promise<void> {
  try {
    return formProvider.updateForm(id, binding(context, id)).catch(() => {});
  } catch {
    // The launcher may remove an instance while a refresh is queued.
    return Promise.resolve();
  }
}

// Keep only form IDs and sizes on disk. Queue updates so a late write cannot undo logout.
export function displayCards(context: common.Context, snapshot: Snapshot): void {
  current = snapshot;
  writes = writes.then(async () => {
    for (const id of instances(context)) {
      await refreshCard(context, id);
    }
  }).catch(() => {});
}

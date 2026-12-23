import { Snapshot } from './CardStore';

interface Work {
  kind: string;
  course_id: number;
  task_id?: number;
  meeting_id?: number;
  count?: number;
  overdue?: boolean;
}

interface Notice {
  id: number;
  read: boolean;
}

export interface Overview {
  pending_imports: number;
  actions: Work[];
  notices: Notice[];
  unread: number;
}

const LABELS: Record<string, string> = {
  'checkin': '课堂签到', 'quiz': '课前小测', 'report': '填写报告', 'revision': '修订报告',
  'review': '批阅报告', 'requests': '处理申请', 'draft': '编辑实验', 'overdue-return': '重交逾期'
};

export function inbox(role: string): string {
  return role + '.notices';
}

export function cardFor(role: string, data: Overview): Snapshot {
  const card = new Snapshot();
  const now = new Date();
  card.updated = (now.getMonth() + 1) + '/' + now.getDate() + ' ' +
    now.getHours().toString().padStart(2, '0') + ':' + now.getMinutes().toString().padStart(2, '0') + ' 同步';
  if (role === 'admin') {
    card.heading = '管理工作台';
    card.task = '批量导入';
    card.detail = data.pending_imports + ' 批待确认';
    card.target = 'admin.imports';
    card.secondary = '人员管理';
    card.shortcut = 'admin.people';
    return card;
  }
  const teacher = role === 'teacher';
  card.heading = teacher ? '教学待办' : '学习待办';
  card.secondary = data.unread + ' 条未读消息';
  card.shortcut = inbox(role);
  const next = data.actions[0];
  if (next) {
    card.task = LABELS[next.kind] ?? '查看待办';
    card.target = [role, next.kind, next.course_id, next.task_id ?? 0, next.meeting_id ?? 0].join('.');
    const reviews = data.actions.filter((w: Work) => w.kind === 'review')
      .reduce((n: number, w: Work) => n + (w.count ?? 0), 0);
    card.detail = teacher && reviews > 0 ? reviews + ' 份报告待批' :
      (next.overdue ? '已逾期 · ' : '') + '共 ' + data.actions.length + ' 项待办';
  } else {
    card.task = data.unread ? '查看消息' : '暂无待办';
    card.detail = data.unread ? card.secondary : '进入工作台';
    if (data.unread) card.target = card.shortcut;
  }
  return card;
}

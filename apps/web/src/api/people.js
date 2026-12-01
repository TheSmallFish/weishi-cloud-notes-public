import { request } from './request.js'

const PEOPLE_PATH = '/api/admin/accounts'

export const people = {
  list({ q, enabled, after, role, pageSize }) {
    const params = new URLSearchParams()
    if (q) params.set('q', q)
    if (role) params.set('role', role)
    if (pageSize) params.set('page_size', pageSize)
    if (enabled === 'deleted') params.set('deleted', true)
    else if (enabled !== '' && enabled != null) params.set('enabled', enabled)
    if (after !== null) params.set('after', after)
    return request(PEOPLE_PATH + '?' + params)
  },
  create(body) { return request(PEOPLE_PATH, 'POST', body) },
  update(id, body) { return request(PEOPLE_PATH + '/' + id, 'PUT', body) },
  reset(id, reason) { return request(PEOPLE_PATH + '/' + id + '/reset-password', 'POST', { reason }) },
  changeDeletion(id, action, reason) { return request(PEOPLE_PATH + '/' + id + '/' + action, 'POST', { reason }) },
  history(id, before) {
    const path = PEOPLE_PATH + '/' + id + '/history'
    return request(before ? path + '?before=' + before : path)
  },
}

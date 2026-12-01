import { request } from './request.js'

const AUTH_PATH = '/api/auth'

export const auth = {
  signIn(loginName, password) {
    return request(AUTH_PATH + '/login', 'POST', {
      login_name: loginName, password, transport: 'browser',
    })
  },
  current() { return request(AUTH_PATH + '/me', 'GET') },
  savePhone(phone_number) { return request(AUTH_PATH + '/profile', 'PUT', { phone_number }) },
  changePassword(current, next) {
    return request(AUTH_PATH + '/password', 'POST', { current_password: current || null, new_password: next })
  },
  signOut() { return request(AUTH_PATH + '/logout', 'POST') },
}

// node_modules/preact/dist/preact.module.js
var e, t, n, r, i, a, o, s, c, l, u, d, f, p, m = {}, h = [], g = /acit|ex(?:s|g|n|p|$)|rph|grid|ows|mnc|ntw|ine[ch]|zoo|^ord|itera/i, _ = Array.isArray;
function v(e, t) {
	for (var n in t) e[n] = t[n];
	return e;
}
function y(e) {
	e && e.parentNode && e.parentNode.removeChild(e);
}
function b(t, n, r) {
	var i, a, o, s = {};
	for (o in n) o == "key" ? i = n[o] : o == "ref" ? a = n[o] : s[o] = n[o];
	if (arguments.length > 2 && (s.children = arguments.length > 3 ? e.call(arguments, 2) : r), typeof t == "function" && t.defaultProps != null) for (o in t.defaultProps) s[o] === void 0 && (s[o] = t.defaultProps[o]);
	return x(t, s, i, a, null);
}
function x(e, r, i, a, o) {
	var s = {
		type: e,
		props: r,
		key: i,
		ref: a,
		__k: null,
		__: null,
		__b: 0,
		__e: null,
		__c: null,
		constructor: void 0,
		__v: o ?? ++n,
		__i: -1,
		__u: 0
	};
	return o == null && t.vnode != null && t.vnode(s), s;
}
function S(e) {
	return e.children;
}
function C(e, t) {
	this.props = e, this.context = t;
}
function w(e, t) {
	if (t == null) return e.__ ? w(e.__, e.__i + 1) : null;
	for (var n; t < e.__k.length; t++) if ((n = e.__k[t]) != null && n.__e != null) return n.__e;
	return typeof e.type == "function" ? w(e) : null;
}
function T(e) {
	if (e.__P && e.__d) {
		var n = e.__v, r = n.__e, i = [], a = [], o = v({}, n);
		o.__v = n.__v + 1, t.vnode && t.vnode(o), P(e.__P, o, n, e.__n, e.__P.namespaceURI, 32 & n.__u ? [r] : null, i, r ?? w(n), !!(32 & n.__u), a), o.__v = n.__v, o.__.__k[o.__i] = o, re(i, o, a), n.__e = n.__ = null, o.__e != r && E(o);
	}
}
function E(e) {
	if ((e = e.__) != null && e.__c != null) return e.__e = e.__c.base = null, e.__k.some(function(t) {
		if (t != null && t.__e != null) return e.__e = e.__c.base = t.__e;
	}), E(e);
}
function D(e) {
	(!e.__d && (e.__d = !0) && r.push(e) && !O.__r++ || i != t.debounceRendering) && ((i = t.debounceRendering) || a)(O);
}
function O() {
	try {
		for (var e, t = 1; r.length;) r.length > t && r.sort(o), e = r.shift(), t = r.length, T(e);
	} finally {
		r.length = O.__r = 0;
	}
}
function ee(e, t, n, r, i, a, o, s, c, l, u) {
	var d, f, p, g, _, v, y = r && r.__k || h, b = t.length;
	for (c = k(n, t, y, c, b), d = 0; d < b; d++) (p = n.__k[d]) != null && (f = p.__i != -1 && y[p.__i] || m, p.__i = d, v = P(e, p, f, i, a, o, s, c, l, u), g = p.__e, p.ref && f.ref != p.ref && (f.ref && ae(f.ref, null, p), u.push(p.ref, p.__c || g, p)), _ == null && g != null && (_ = g), 4 & p.__u ? (c = A(p, c, e), f.__e && (f.__e = null)) : typeof p.type == "function" && v !== void 0 ? c = v : g && (c = g.nextSibling), p.__u &= -7);
	return n.__e = _, c;
}
function k(e, t, n, r, i) {
	var a, o, s, c, l, u = n.length, d = u, f = 0;
	for (e.__k = Array(i), a = 0; a < i; a++) (o = t[a]) != null && typeof o != "boolean" && typeof o != "function" ? (typeof o == "string" || typeof o == "number" || typeof o == "bigint" || o.constructor == String ? o = e.__k[a] = x(null, o, null, null, null) : _(o) ? o = e.__k[a] = x(S, { children: o }, null, null, null) : o.constructor === void 0 && o.__b > 0 ? o = e.__k[a] = x(o.type, o.props, o.key, o.ref ? o.ref : null, o.__v) : e.__k[a] = o, c = a + f, o.__ = e, o.__b = e.__b + 1, s = null, (l = o.__i = te(o, n, c, d)) != -1 && (d--, (s = n[l]) && (s.__u |= 2)), s == null || s.__v == null ? (l == -1 && (i > u ? f-- : i < u && f++), typeof o.type != "function" && (o.__u |= 4)) : l != c && (l == c - 1 ? f-- : l == c + 1 ? f++ : (l > c ? f-- : f++, o.__u |= 4))) : e.__k[a] = null;
	if (d) for (a = 0; a < u; a++) (s = n[a]) != null && !(2 & s.__u) && (s.__e == r && (r = w(s)), I(s, s));
	return r;
}
function A(e, t, n) {
	var r, i;
	if (typeof e.type == "function") {
		for (r = e.__k, i = 0; r && i < r.length; i++) r[i] && (r[i].__ = e, t = A(r[i], t, n));
		return t;
	}
	e.__e != t && (t && e.type && !t.parentNode && (t = w(e)), t = n.insertBefore(e.__e, t || null));
	do
		t = t && t.nextSibling;
	while (t != null && t.nodeType == 8);
	return t;
}
function te(e, t, n, r) {
	var i, a, o, s = e.key, c = e.type, l = t[n], u = l != null && !(2 & l.__u);
	if (l === null && s == null || u && s == l.key && c == l.type) return n;
	if (r > +!!u) {
		for (i = n - 1, a = n + 1; i >= 0 || a < t.length;) if ((l = t[o = i >= 0 ? i-- : a++]) != null && !(2 & l.__u) && s == l.key && c == l.type) return o;
	}
	return -1;
}
function j(e, t, n) {
	t[0] == "-" ? e.setProperty(t, n ?? "") : e[t] = n == null ? "" : typeof n != "number" || g.test(t) ? n : n + "px";
}
function M(e, t, n, r, i) {
	var a, o;
	e: if (t == "style") {
		if (typeof n == "string") e.style.cssText = n;
		else {
			if (typeof r == "string" && (e.style.cssText = r = ""), r) for (t in r) n && t in n || j(e.style, t, "");
			if (n) for (t in n) r && n[t] == r[t] || j(e.style, t, n[t]);
		}
	} else if (t[0] == "o" && t[1] == "n") a = t != (t = t.replace(u, "$1")), o = t.toLowerCase(), t = o in e || t == "onFocusOut" || t == "onFocusIn" ? o.slice(2) : t.slice(2), e.l || (e.l = {}), e.l[t + a] = n, n ? r ? n[l] = r[l] : (n[l] = d, e.addEventListener(t, a ? p : f, a)) : e.removeEventListener(t, a ? p : f, a);
	else {
		if (i == "http://www.w3.org/2000/svg") t = t.replace(/xlink(H|:h)/, "h").replace(/sName$/, "s");
		else if (t != "width" && t != "height" && t != "href" && t != "list" && t != "form" && t != "tabIndex" && t != "download" && t != "rowSpan" && t != "colSpan" && t != "role" && t != "popover" && t in e) try {
			e[t] = n ?? "";
			break e;
		} catch {}
		typeof n == "function" || (n == null || !1 === n && t[4] != "-" ? e.removeAttribute(t) : e.setAttribute(t, t == "popover" && n == 1 ? "" : n));
	}
}
function N(e) {
	return function(n) {
		if (this.l) {
			var r = this.l[n.type + e];
			if (n[c] == null) n[c] = d++;
			else if (n[c] < r[l]) return;
			return r(t.event ? t.event(n) : n);
		}
	};
}
function P(e, n, r, i, a, o, s, c, l, u) {
	var d, f, p, m, g, b, x, T, E, D, O, k, A, te, j, M, N = n.type;
	if (n.constructor !== void 0) return null;
	128 & r.__u && (l = !!(32 & r.__u), o = [c = n.__e = r.__e]), (d = t.__b) && d(n);
	e: if (typeof N == "function") {
		f = s.length;
		try {
			if (E = n.props, D = N.prototype && N.prototype.render, O = (d = N.contextType) && i[d.__c], k = d ? O ? O.props.value : d.__ : i, r.__c ? T = (p = n.__c = r.__c).__ = p.__E : (D ? n.__c = p = new N(E, k) : (n.__c = p = new C(E, k), p.constructor = N, p.render = oe), O && O.sub(p), p.state || (p.state = {}), p.__n = i, m = p.__d = !0, p.__h = [], p._sb = []), D && p.__s == null && (p.__s = p.state), D && N.getDerivedStateFromProps != null && (p.__s == p.state && (p.__s = v({}, p.__s)), v(p.__s, N.getDerivedStateFromProps(E, p.__s))), g = p.props, b = p.state, p.__v = n, m) D && N.getDerivedStateFromProps == null && p.componentWillMount != null && p.componentWillMount(), D && p.componentDidMount != null && p.__h.push(p.componentDidMount);
			else {
				if (D && N.getDerivedStateFromProps == null && E !== g && p.componentWillReceiveProps != null && p.componentWillReceiveProps(E, k), n.__v == r.__v || !p.__e && p.shouldComponentUpdate != null && !1 === p.shouldComponentUpdate(E, p.__s, k)) {
					n.__v != r.__v && (p.props = E, p.state = p.__s, p.__d = !1), n.__e = r.__e, n.__k = r.__k, n.__k.some(function(e) {
						e && (e.__ = n);
					}), h.push.apply(p.__h, p._sb), p._sb = [], p.__h.length && s.push(p), c = w(r);
					break e;
				}
				p.componentWillUpdate != null && p.componentWillUpdate(E, p.__s, k), D && p.componentDidUpdate != null && p.__h.push(function() {
					p.componentDidUpdate(g, b, x);
				});
			}
			if (p.context = k, p.props = E, p.__P = e, p.__e = !1, A = t.__r, te = 0, D) p.state = p.__s, p.__d = !1, A && A(n), d = p.render(p.props, p.state, p.context), h.push.apply(p.__h, p._sb), p._sb = [];
			else do
				p.__d = !1, A && A(n), d = p.render(p.props, p.state, p.context), p.state = p.__s;
			while (p.__d && ++te < 25);
			p.state = p.__s, p.getChildContext != null && (i = v(v({}, i), p.getChildContext())), D && !m && p.getSnapshotBeforeUpdate != null && (x = p.getSnapshotBeforeUpdate(g, b)), j = d != null && d.type === S && d.key == null ? F(d.props.children) : d, c = ee(e, _(j) ? j : [j], n, r, i, a, o, s, c, l, u), p.base = n.__e, n.__u &= -161, p.__h.length && s.push(p), T && (p.__E = p.__ = null);
		} catch (e) {
			if (s.length = f, n.__v = null, l || o != null) {
				if (e.then) {
					for (n.__u |= l ? 160 : 128; c && c.nodeType == 8 && c.nextSibling;) c = c.nextSibling;
					o != null && (o[o.indexOf(c)] = null), n.__e = c;
				} else if (o != null) for (M = o.length; M--;) y(o[M]);
			} else n.__e = r.__e;
			n.__k ?? (n.__k = r.__k || []), e.then || ne(n), t.__e(e, n, r);
		}
	} else o == null && n.__v == r.__v ? (n.__k = r.__k, n.__e = r.__e) : c = n.__e = ie(r.__e, n, r, i, a, o, s, l, u);
	return (d = t.diffed) && d(n), 128 & n.__u ? void 0 : c;
}
function ne(e) {
	e && (e.__c && (e.__c.__e = !0), e.__k && e.__k.some(ne));
}
function re(e, n, r) {
	for (var i = 0; i < r.length; i++) ae(r[i], r[++i], r[++i]);
	t.__c && t.__c(n, e), e.some(function(n) {
		try {
			e = n.__h, n.__h = [], e.some(function(e) {
				e.call(n);
			});
		} catch (e) {
			t.__e(e, n.__v);
		}
	});
}
function F(e) {
	return typeof e != "object" || !e || e.__b > 0 ? e : _(e) ? e.map(F) : e.constructor === void 0 ? v({}, e) : null;
}
function ie(n, r, i, a, o, s, c, l, u) {
	var d, f, p, h, g, v, b, x = i.props || m, S = r.props, C = r.type;
	if (C == "svg" ? o = "http://www.w3.org/2000/svg" : C == "math" ? o = "http://www.w3.org/1998/Math/MathML" : o || (o = "http://www.w3.org/1999/xhtml"), s != null) {
		for (d = 0; d < s.length; d++) if ((g = s[d]) && "setAttribute" in g == !!C && (C ? g.localName == C : g.nodeType == 3)) {
			n = g, s[d] = null;
			break;
		}
	}
	if (n == null) {
		if (C == null) return document.createTextNode(S);
		n = document.createElementNS(o, C, S.is && S), l && (t.__m && t.__m(r, s), l = !1), s = null;
	}
	if (C == null) x === S || l && n.data == S || (n.data = S);
	else {
		if (s = C == "textarea" && S.defaultValue != null ? null : s && e.call(n.childNodes), !l && s != null) for (x = {}, d = 0; d < n.attributes.length; d++) x[(g = n.attributes[d]).name] = g.value;
		for (d in x) g = x[d], d == "dangerouslySetInnerHTML" ? p = g : d == "children" || d in S || d == "value" && "defaultValue" in S || d == "checked" && "defaultChecked" in S || M(n, d, null, g, o);
		for (d in S) g = S[d], d == "children" ? h = g : d == "dangerouslySetInnerHTML" ? f = g : d == "value" ? v = g : d == "checked" ? b = g : l && typeof g != "function" || x[d] === g || M(n, d, g, x[d], o);
		if (f) l || p && (f.__html == p.__html || f.__html == n.innerHTML) || (n.innerHTML = f.__html), r.__k = [];
		else if (p && (n.innerHTML = ""), ee(r.type == "template" ? n.content : n, _(h) ? h : [h], r, i, a, C == "foreignObject" ? "http://www.w3.org/1999/xhtml" : o, s, c, s ? s[0] : i.__k && w(i, 0), l, u), s != null) for (d = s.length; d--;) y(s[d]);
		l && C != "textarea" || (d = "value", C == "progress" && v == null ? n.removeAttribute("value") : v != null && (v !== n[d] || C == "progress" && !v || C == "option" && v != x[d]) && M(n, d, v, x[d], o), d = "checked", b != null && b != n[d] && M(n, d, b, x[d], o));
	}
	return n;
}
function ae(e, n, r) {
	try {
		if (typeof e == "function") {
			var i = typeof e.__u == "function";
			i && e.__u(), i && n == null || (e.__u = e(n));
		} else e.current = n;
	} catch (e) {
		t.__e(e, r);
	}
}
function I(e, n, r) {
	var i, a;
	if (t.unmount && t.unmount(e), (i = e.ref) && (i.current && i.current != e.__e || ae(i, null, n)), (i = e.__c) != null) {
		if (i.componentWillUnmount) try {
			i.componentWillUnmount();
		} catch (e) {
			t.__e(e, n);
		}
		i.base = i.__P = i.__n = null;
	}
	if (i = e.__k) for (a = 0; a < i.length; a++) i[a] && I(i[a], n, r || typeof e.type != "function");
	r || y(e.__e), e.__c = e.__ = e.__e = void 0;
}
function oe(e, t, n) {
	return this.constructor(e, n);
}
function L(n, r, i) {
	var a, o, s, c;
	r == document && (r = document.documentElement), t.__ && t.__(n, r), o = (a = typeof i == "function") ? null : i && i.__k || r.__k, s = [], c = [], P(r, n = (!a && i || r).__k = b(S, null, [n]), o || m, m, r.namespaceURI, !a && i ? [i] : o ? null : r.firstChild ? e.call(r.childNodes) : null, s, !a && i ? i : o ? o.__e : r.firstChild, a, c), re(s, n, c), n.props.children = null;
}
e = h.slice, t = { __e: function(e, t, n, r) {
	for (var i, a, o; t = t.__;) if ((i = t.__c) && !i.__) try {
		if ((a = i.constructor) && a.getDerivedStateFromError != null && (i.setState(a.getDerivedStateFromError(e)), o = i.__d), i.componentDidCatch != null && (i.componentDidCatch(e, r || {}), o = i.__d), o) return i.__E = i;
	} catch (t) {
		e = t;
	}
	throw e;
} }, n = 0, C.prototype.setState = function(e, t) {
	var n = this.__s != null && this.__s != this.state ? this.__s : this.__s = v({}, this.state);
	typeof e == "function" && (e = e(v({}, n), this.props)), e && v(n, e), e != null && this.__v && (t && this._sb.push(t), D(this));
}, C.prototype.forceUpdate = function(e) {
	this.__v && (this.__e = !0, e && this.__h.push(e), D(this));
}, C.prototype.render = S, r = [], a = typeof Promise == "function" ? Promise.prototype.then.bind(Promise.resolve()) : setTimeout, o = function(e, t) {
	return e.__v.__b - t.__v.__b;
}, O.__r = 0, s = Math.random().toString(8), c = "__d" + s, l = "__a" + s, u = /(PointerCapture)$|Capture$/i, d = 0, f = N(!1), p = N(!0);
// node_modules/preact/hooks/dist/hooks.module.js
var se, R, ce, le, ue = 0, z = [], B = t, de = B.__b, fe = B.__r, pe = B.diffed, V = B.__c, H = B.unmount, me = B.__;
function he(e, t) {
	B.__h && B.__h(R, e, ue || t), ue = 0;
	var n = R.__H || (R.__H = {
		__: [],
		__h: []
	});
	return e >= n.__.length && n.__.push({}), n.__[e];
}
function U(e) {
	return ue = 1, W(Te, e);
}
function W(e, t, n) {
	var r = he(se++, 2);
	if (r.t = e, !r.__c && (r.__ = [n ? n(t) : Te(void 0, t), function(e) {
		var t = r.__N ? r.__N[0] : r.__[0], n = r.t(t, e);
		t !== n && (r.__N = [n, r.__[1]], r.__c.setState({}));
	}], r.__c = R, !R.__f)) {
		var i = function(e, t, n) {
			if (!r.__c.__H) return !0;
			var i = !1, o = r.__c.props !== e;
			if (r.__c.__H.__.some(function(e) {
				if (e.__N) {
					i = !0;
					var t = e.__[0];
					e.__ = e.__N, e.__N = void 0, t !== e.__[0] && (o = !0);
				}
			}), a) {
				var s = a.call(this, e, t, n);
				return i ? s || o : s;
			}
			return !i || o;
		};
		R.__f = !0;
		var a = R.shouldComponentUpdate, o = R.componentWillUpdate;
		R.componentWillUpdate = function(e, t, n) {
			if (this.__e) {
				var r = a;
				a = void 0, i(e, t, n), a = r;
			}
			o && o.call(this, e, t, n);
		}, R.shouldComponentUpdate = i;
	}
	return r.__N || r.__;
}
function ge(e, t) {
	var n = he(se++, 3);
	!B.__s && we(n.__H, t) && (n.__ = e, n.u = t, R.__H.__h.push(n));
}
function G(e) {
	return ue = 5, _e(function() {
		return { current: e };
	}, []);
}
function _e(e, t) {
	var n = he(se++, 7);
	return we(n.__H, t) && (n.__ = e(), n.__H = t, n.__h = e), n.__;
}
function ve(e, t) {
	return ue = 8, _e(function() {
		return e;
	}, t);
}
function ye() {
	for (var e; e = z.shift();) {
		var t = e.__H;
		if (e.__P && t) try {
			t.__h.some(Se), t.__h.some(Ce), t.__h = [];
		} catch (n) {
			t.__h = [], B.__e(n, e.__v);
		}
	}
}
B.__b = function(e) {
	R = null, de && de(e);
}, B.__ = function(e, t) {
	e && t.__k && t.__k.__m && (e.__m = t.__k.__m), me && me(e, t);
}, B.__r = function(e) {
	fe && fe(e), se = 0;
	var t = (R = e.__c).__H;
	t && (ce === R ? (t.__h = [], R.__h = [], t.__.some(function(e) {
		e.__N && (e.__ = e.__N), e.u = e.__N = void 0;
	})) : (t.__h.some(Se), t.__h.some(Ce), t.__h = [], se = 0)), ce = R;
}, B.diffed = function(e) {
	pe && pe(e);
	var t = e.__c;
	t && t.__H && (t.__H.__h.length && (z.push(t) !== 1 && le === B.requestAnimationFrame || ((le = B.requestAnimationFrame) || xe)(ye)), t.__H.__.some(function(e) {
		e.u && (e.__H = e.u, e.u = void 0);
	})), ce = R = null;
}, B.__c = function(e, t) {
	t.some(function(e) {
		try {
			e.__h.some(Se), e.__h = e.__h.filter(function(e) {
				return !e.__ || Ce(e);
			});
		} catch (n) {
			t.some(function(e) {
				e.__h && (e.__h = []);
			}), t = [], B.__e(n, e.__v);
		}
	}), V && V(e, t);
}, B.unmount = function(e) {
	H && H(e);
	var t, n = e.__c;
	n && n.__H && (n.__H.__.some(function(e) {
		try {
			Se(e);
		} catch (e) {
			t = e;
		}
	}), n.__H = void 0, t && B.__e(t, n.__v));
};
var be = typeof requestAnimationFrame == "function";
function xe(e) {
	var t, n = function() {
		clearTimeout(r), be && cancelAnimationFrame(t), setTimeout(e);
	}, r = setTimeout(n, 35);
	be && (t = requestAnimationFrame(n));
}
function Se(e) {
	var t = R, n = e.__c;
	typeof n == "function" && (e.__c = void 0, n()), R = t;
}
function Ce(e) {
	var t = R;
	e.__c = e.__(), R = t;
}
function we(e, t) {
	return !e || e.length !== t.length || t.some(function(t, n) {
		return t !== e[n];
	});
}
function Te(e, t) {
	return typeof t == "function" ? t(e) : t;
}
// src/lib/api.ts
function K(e = {}) {
	return {
		"X-Requested-With": "XMLHttpRequest",
		...e
	};
}
function Ee(e) {
	e === 401 && window.evoEdition === "Enterprise" && window.evoApp?.requireLogin && window.evoApp.requireLogin();
}
async function q(e) {
	let t = "";
	try {
		let n = await e.text();
		if (n) try {
			let e = JSON.parse(n);
			t = typeof e.detail == "string" ? e.detail : Array.isArray(e.detail) ? e.detail.map((e) => typeof e == "object" && e && "msg" in e ? String(e.msg) : String(e)).join("; ") : typeof e.error == "string" ? e.error : typeof e.message == "string" ? e.message : n;
		} catch {
			t = n;
		}
	} catch {}
	let n = Error(t || `HTTP ${e.status}`);
	return n.status = e.status, n;
}
async function J(e, t) {
	let n = await fetch(e, {
		credentials: "same-origin",
		headers: K(),
		signal: t
	});
	if (!n.ok) throw Ee(n.status), await q(n);
	return await n.json();
}
async function Y(e, t = {}, n) {
	let r = await fetch(e, {
		method: "POST",
		credentials: "same-origin",
		headers: K({ "Content-Type": "application/json" }),
		body: JSON.stringify(t),
		signal: n
	});
	if (!r.ok) throw Ee(r.status), await q(r);
	return await r.json();
}
async function De(e) {
	let t = await fetch(e, {
		method: "DELETE",
		credentials: "same-origin",
		headers: K()
	});
	if (!t.ok) throw Ee(t.status), await q(t);
	return await t.json();
}
async function Oe(e, t) {
	let n = await fetch(e, {
		method: "POST",
		credentials: "same-origin",
		headers: K(),
		body: t
	});
	if (!n.ok) throw Ee(n.status), await q(n);
	return await n.json();
}
function X(e, t) {
	let n = "message", r = [];
	for (let t of e.split("\n")) t.startsWith("event:") ? n = t.slice(6).trim() : t.startsWith("data:") && r.push(t.slice(5).trim());
	let i = r.join("\n");
	if (i) try {
		t(n, JSON.parse(i));
	} catch {
		t(n, { raw: i });
	}
}
async function ke(e, t, n, r) {
	let i = await fetch(e, {
		method: "POST",
		credentials: "same-origin",
		headers: K({ "Content-Type": "application/json" }),
		body: JSON.stringify(t),
		signal: r
	});
	if (!i.ok || !i.body) throw Ee(i.status), await q(i);
	let a = i.body.getReader(), o = new TextDecoder("utf-8"), s = "";
	for (;;) {
		let { value: e, done: t } = await a.read();
		if (t) break;
		s += o.decode(e, { stream: !0 }).replace(/\r\n/g, "\n");
		let r = s.split("\n\n");
		s = r.pop() || "";
		for (let e of r) e.trim() && X(e, n);
	}
	s.trim() && X(s, n);
}
function Ae(e, t = "info") {
	let n = document.getElementById("toast-container");
	if (!n) return;
	let r = {
		ok: "✅",
		warn: "⚠️",
		error: "❌",
		info: "ℹ️"
	}, i = String(e || ""), a = /^[✅⚠️❌ℹ️🎉🔒🔓🔍🧹💾🚀⚡📋🤖🛡️📚]/.test(i.trim()), o = document.createElement("div");
	o.className = `toast ${t}`, o.textContent = a ? i : `${r[t]} ${i}`, o.onclick = () => o.remove(), n.appendChild(o), window.setTimeout(() => o.remove(), 4500);
}
async function je(e, t = "Nội dung") {
	try {
		await navigator.clipboard.writeText(e), Ae(`Đã sao chép ${t}!`, "ok");
	} catch {
		let n = document.createElement("textarea");
		n.value = e, document.body.appendChild(n), n.select(), document.execCommand("copy"), n.remove(), Ae(`Đã sao chép ${t}!`, "ok");
	}
}
// node_modules/preact/jsx-runtime/dist/jsxRuntime.module.js
var Me = 0;
Array.isArray;
function Z(e, n, r, i, a, o) {
	n || (n = {});
	var s, c, l = n;
	if ("ref" in l) for (c in l = {}, n) c == "ref" ? s = n[c] : l[c] = n[c];
	var u = {
		type: e,
		props: l,
		key: r,
		ref: s,
		__k: null,
		__: null,
		__b: 0,
		__e: null,
		__c: null,
		constructor: void 0,
		__v: --Me,
		__i: -1,
		__u: 0,
		__source: a,
		__self: o
	};
	if (typeof e == "function" && (s = e.defaultProps)) for (c in s) l[c] === void 0 && (l[c] = s[c]);
	return t.vnode && t.vnode(u), u;
}
// src/components/ui.tsx
function Q({ tone: e = "info", compact: t = !1, children: n }) {
	return /* @__PURE__ */ Z("span", {
		class: `chip chip-${e === "accent" ? "info u-chip-accent" : e}${t ? " chip-compact" : ""}`,
		children: n
	});
}
function Ne({ label: e, value: t, maxVal: n = 1, suffix: r = "" }) {
	let i = Number(t), a = Number.isFinite(i), o = a ? Math.max(0, Math.min(100, i / n * 100)) : 0, s = o >= 75 ? "ok" : o >= 50 ? "warn" : "danger", c = a ? n === 1 ? `${(i * 100).toFixed(1)}%` : `${i.toFixed(2)}${r}` : "N/A", l = Math.round(o / 5) * 5;
	return /* @__PURE__ */ Z("div", {
		class: "metric-card",
		children: [
			/* @__PURE__ */ Z("div", {
				class: "metric-label",
				children: e
			}),
			/* @__PURE__ */ Z("div", {
				class: "metric-val",
				children: c
			}),
			/* @__PURE__ */ Z("div", {
				class: "bar-track",
				children: /* @__PURE__ */ Z("div", { class: `bar-fill ${s} u-pct-${l}` })
			})
		]
	});
}
function Pe({ icon: e = "✨", title: t, subtitle: n, action: r }) {
	return /* @__PURE__ */ Z("div", {
		class: "u-empty-state",
		children: [
			/* @__PURE__ */ Z("div", {
				class: "u-empty-icon",
				"aria-hidden": "true",
				children: e
			}),
			/* @__PURE__ */ Z("div", {
				class: "u-empty-title",
				children: t
			}),
			n && /* @__PURE__ */ Z("p", {
				class: "u-empty-sub",
				children: n
			}),
			r && /* @__PURE__ */ Z("div", {
				class: "u-empty-actions",
				children: r
			})
		]
	});
}
function Fe(e) {
	let t = [], n = /(`[^`]+`|\*\*[^*]+\*\*|\*[^*\n]+\*|\[\d{1,2}\])/g, r = 0, i, a = 0;
	for (; (i = n.exec(e)) !== null;) {
		i.index > r && t.push(e.slice(r, i.index));
		let n = i[0];
		n.startsWith("`") && n.endsWith("`") ? t.push(/* @__PURE__ */ Z("code", {
			class: "md-inline-code",
			children: n.slice(1, -1)
		}, a++)) : n.startsWith("**") && n.endsWith("**") ? t.push(/* @__PURE__ */ Z("strong", { children: n.slice(2, -2) }, a++)) : n.startsWith("*") && n.endsWith("*") ? t.push(/* @__PURE__ */ Z("em", { children: n.slice(1, -1) }, a++)) : n.startsWith("[") && n.endsWith("]") ? t.push(/* @__PURE__ */ Z("span", {
			class: "cite-inline",
			children: n
		}, a++)) : t.push(n), r = i.index + n.length;
	}
	return r < e.length && t.push(e.slice(r)), t;
}
function Ie(e) {
	let t = e.replace(/\r\n/g, "\n").split("\n"), n = [], r = 0, i = 0;
	for (; r < t.length;) {
		let e = t[r], a = e.trim();
		if (!a) {
			r += 1;
			continue;
		}
		if (a.startsWith("```")) {
			let e = a.slice(3).trim() || "text", o = [];
			for (r += 1; r < t.length && !t[r].trim().startsWith("```");) o.push(t[r]), r += 1;
			r < t.length && (r += 1);
			let s = o.join("\n");
			n.push(/* @__PURE__ */ Z("div", {
				class: "md-code-wrap",
				children: [/* @__PURE__ */ Z("div", {
					class: "md-code-head",
					children: [/* @__PURE__ */ Z("span", {
						class: "md-code-lang",
						children: e
					}), /* @__PURE__ */ Z("button", {
						type: "button",
						class: "btn-md-copy",
						onClick: () => {
							je(s, "Code");
						},
						children: "📋 Copy"
					})]
				}), /* @__PURE__ */ Z("pre", {
					class: "md-pre",
					children: /* @__PURE__ */ Z("code", { children: s })
				})]
			}, i++));
			continue;
		}
		if (a.startsWith("|") && a.endsWith("|") && r + 1 < t.length && /^\|[\s:|-]+\|$/.test(t[r + 1].trim())) {
			let e = a.slice(1, -1).split("|").map((e) => e.trim());
			r += 2;
			let o = [];
			for (; r < t.length && t[r].trim().startsWith("|") && t[r].trim().endsWith("|");) o.push(t[r].trim().slice(1, -1).split("|").map((e) => e.trim())), r += 1;
			n.push(/* @__PURE__ */ Z("div", {
				class: "md-table-wrap",
				children: /* @__PURE__ */ Z("table", { children: [/* @__PURE__ */ Z("thead", { children: /* @__PURE__ */ Z("tr", { children: e.map((e, t) => /* @__PURE__ */ Z("th", { children: Fe(e) }, t)) }) }), /* @__PURE__ */ Z("tbody", { children: o.map((e, t) => /* @__PURE__ */ Z("tr", { children: e.map((e, t) => /* @__PURE__ */ Z("td", { children: Fe(e) }, t)) }, t)) })] })
			}, i++));
			continue;
		}
		let o = a.match(/^(#{1,4})\s+(.+)$/);
		if (o) {
			let e = o[1].length, t = Fe(o[2]);
			e === 1 ? n.push(/* @__PURE__ */ Z("h2", {
				class: "md-h",
				children: t
			}, i++)) : e === 2 ? n.push(/* @__PURE__ */ Z("h3", {
				class: "md-h",
				children: t
			}, i++)) : e === 3 ? n.push(/* @__PURE__ */ Z("h4", {
				class: "md-h",
				children: t
			}, i++)) : n.push(/* @__PURE__ */ Z("h5", {
				class: "md-h",
				children: t
			}, i++)), r += 1;
		} else if (a.startsWith("> ")) n.push(/* @__PURE__ */ Z("blockquote", {
			class: "md-quote",
			children: Fe(a.slice(2))
		}, i++)), r += 1;
		else if (/^[-*•]\s+/.test(a)) {
			let e = [];
			for (; r < t.length && /^[-*•]\s+/.test(t[r].trim());) e.push(t[r].trim().replace(/^[-*•]\s+/, "")), r += 1;
			n.push(/* @__PURE__ */ Z("ul", {
				class: "md-list",
				children: e.map((e, t) => /* @__PURE__ */ Z("li", { children: Fe(e) }, t))
			}, i++));
		} else if (/^\d+\.\s+/.test(a)) {
			let e = [];
			for (; r < t.length && /^\d+\.\s+/.test(t[r].trim());) e.push(t[r].trim().replace(/^\d+\.\s+/, "")), r += 1;
			n.push(/* @__PURE__ */ Z("ol", {
				class: "md-list",
				children: e.map((e, t) => /* @__PURE__ */ Z("li", { children: Fe(e) }, t))
			}, i++));
		} else n.push(/* @__PURE__ */ Z("p", {
			class: "md-p",
			children: Fe(e)
		}, i++)), r += 1;
	}
	return n;
}
function Le({ text: e, thinkingLabel: t = "🧠 Quá trình suy luận (<think>)" }) {
	let n = String(e || ""), r = n.match(/<think>([\s\S]*?)(?:<\/think>|$)/i);
	if (!r) return /* @__PURE__ */ Z("div", {
		class: "md-body",
		"data-no-i18n": "1",
		children: Ie(n)
	});
	let i = r[1].trim(), a = n.replace(r[0], "").trim();
	return /* @__PURE__ */ Z("div", {
		class: "md-body",
		"data-no-i18n": "1",
		children: [/* @__PURE__ */ Z("details", {
			class: "pg-think-box",
			open: !0,
			children: [/* @__PURE__ */ Z("summary", { children: t }), /* @__PURE__ */ Z("div", {
				class: "pg-think-body",
				children: Ie(i)
			})]
		}), a && Ie(a)]
	});
}
function Re({ citations: e, headerLabel: t = "📚 Nguồn trích dẫn" }) {
	return !Array.isArray(e) || e.length === 0 ? null : /* @__PURE__ */ Z("div", {
		class: "citations-wrap",
		"data-no-i18n": "1",
		children: [/* @__PURE__ */ Z("div", {
			class: "citations-title",
			children: [
				t,
				" (",
				e.length,
				")"
			]
		}), e.map((e, t) => {
			let n = e.index ?? t + 1, r = e.doc_id || "document", i = [];
			return e.page && i.push(`Trang ${e.page}`), e.has_table && i.push("📊 Bảng"), e.section_path && i.push(e.section_path), e.score != null && Number.isFinite(Number(e.score)) && i.push(`score ${Number(e.score).toFixed(3)}`), /* @__PURE__ */ Z("details", {
				class: "citation-card",
				children: [/* @__PURE__ */ Z("summary", { children: [
					/* @__PURE__ */ Z("span", {
						class: "cite-badge",
						children: [
							"[",
							n,
							"]"
						]
					}),
					/* @__PURE__ */ Z("strong", { children: r }),
					i.length > 0 && /* @__PURE__ */ Z("span", {
						class: "u-cite-meta",
						children: i.join(" • ")
					})
				] }), /* @__PURE__ */ Z("div", {
					class: "citation-body",
					children: e.text || e.snippet || ""
				})]
			}, t);
		})]
	});
}
// src/i18n/translations.ts
var ze = /* @__PURE__ */ new Set([
	"vi",
	"en",
	"fr",
	"de",
	"ru",
	"zh",
	"ja",
	"ko"
]), Be = {
	"ws.tab.workspace": {
		vi: "💬 AI Workspace Hợp nhất",
		en: "💬 Unified AI Workspace",
		fr: "💬 Espace IA Unifié",
		de: "💬 Einheitlicher KI-Workspace",
		ru: "💬 Единое ИИ-пространство",
		zh: "💬 统一 AI 工作台",
		ja: "💬 統合 AI ワークスペース",
		ko: "💬 통합 AI 워크스페이스"
	},
	"ws.tab.runner": {
		vi: "⚡ Model Runner, Catalog & LoRA Lab",
		en: "⚡ Model Runner, Catalog & LoRA Lab",
		fr: "⚡ Model Runner, Catalogue & LoRA",
		de: "⚡ Model Runner, Katalog & LoRA-Lab",
		ru: "⚡ Model Runner, Каталог и LoRA",
		zh: "⚡ 模型运行器、目录与 LoRA 实验室",
		ja: "⚡ Model Runner・カタログ・LoRA ラボ",
		ko: "⚡ 모델 러너, 카탈로그 & LoRA 랩"
	},
	"ws.mode.chat": {
		vi: "💬 Phiên Chat",
		en: "💬 Chat Sessions",
		fr: "💬 Sessions Chat",
		de: "💬 Chat-Sitzungen",
		ru: "💬 Чат-сессии",
		zh: "💬 对话会话",
		ja: "💬 チャット履歴",
		ko: "💬 채팅 세션"
	},
	"ws.mode.dpo": {
		vi: "🗂️ Workspace DPO",
		en: "🗂️ SQLite Workspaces",
		fr: "🗂️ Espaces SQLite",
		de: "🗂️ SQLite-Workspaces",
		ru: "🗂️ Рабочие области",
		zh: "🗂️ 持久化工作区",
		ja: "🗂️ 永続ワークスペース",
		ko: "🗂️ SQLite 워크스페이스"
	},
	"ws.new_chat": {
		vi: "➕ Cuộc trò chuyện mới",
		en: "➕ New Chat",
		fr: "➕ Nouveau chat",
		de: "➕ Neuer Chat",
		ru: "➕ Новый чат",
		zh: "➕ 新建对话",
		ja: "➕ 新規チャット",
		ko: "➕ 새 대화"
	},
	"ws.new_session": {
		vi: "➕ Phiên mới",
		en: "➕ New Session",
		fr: "➕ Nouvelle session",
		de: "➕ Neue Sitzung",
		ru: "➕ Новая сессия",
		zh: "➕ 新建会话",
		ja: "➕ 新規セッション",
		ko: "➕ 새 세션"
	},
	"ws.search_sessions": {
		vi: "Lọc cuộc trò chuyện...",
		en: "Filter conversations...",
		fr: "Filtrer les discussions...",
		de: "Gespräche filtern...",
		ru: "Фильтр диалогов...",
		zh: "筛选对话...",
		ja: "会話を検索...",
		ko: "대화 검색..."
	},
	"ws.empty_sessions": {
		vi: "Chưa có lịch sử. Hãy gửi tin nhắn đầu tiên!",
		en: "No history yet. Send your first message!",
		fr: "Aucun historique. Envoyez un message !",
		de: "Noch kein Verlauf. Starten Sie eine Nachricht!",
		ru: "Истории пока нет. Отправьте первое сообщение!",
		zh: "暂无历史记录，发送第一条消息开始吧！",
		ja: "履歴がありません。最初のメッセージを送信しましょう！",
		ko: "대화 기록이 없습니다. 첫 메시지를 보내보세요!"
	},
	"ws.export_dpo": {
		vi: "📦 Xuất DPO",
		en: "📦 Export DPO",
		fr: "📦 Exporter DPO",
		de: "📦 DPO exportieren",
		ru: "📦 Экспорт DPO",
		zh: "📦 导出 DPO",
		ja: "📦 DPO 出力",
		ko: "📦 DPO 내보내기"
	},
	"ws.new_ws_placeholder": {
		vi: "Tên workspace mới...",
		en: "New workspace name...",
		fr: "Nom du workspace...",
		de: "Neuer Workspace-Name...",
		ru: "Имя рабочей области...",
		zh: "新工作区名称...",
		ja: "新規ワークスペース名...",
		ko: "새 워크스페이스 이름..."
	},
	"ws.model_settings": {
		vi: "⚙️ Model & Tham số",
		en: "⚙️ Model & Params",
		fr: "⚙️ Modèle & Paramètres",
		de: "⚙️ Modell & Parameter",
		ru: "⚙️ Модель и параметры",
		zh: "⚙️ 模型与参数",
		ja: "⚙️ モデル・設定",
		ko: "⚙️ 모델 및 설정"
	},
	"ws.prompt_lib": {
		vi: "📚 Mẫu Prompt",
		en: "📚 Prompts",
		fr: "📚 Prompts",
		de: "📚 Prompts",
		ru: "📚 Промпты",
		zh: "📚 提示词库",
		ja: "📚 プロンプト",
		ko: "📚 프롬프트"
	},
	"ws.clear": {
		vi: "🧹 Làm mới",
		en: "🧹 Clear",
		fr: "🧹 Effacer",
		de: "🧹 Leeren",
		ru: "🧹 Очистить",
		zh: "🧹 清空",
		ja: "🧹 クリア",
		ko: "🧹 지우기"
	},
	"ws.rag_toggle": {
		vi: "📚 Kho tri thức .vaidb",
		en: "📚 .vaidb Knowledge",
		fr: "📚 Base .vaidb",
		de: "📚 .vaidb Wissen",
		ru: "📚 База .vaidb",
		zh: "📚 .vaidb 知识库",
		ja: "📚 .vaidb 知識ベース",
		ko: "📚 .vaidb 지식베이스"
	},
	"ws.memgpt_toggle": {
		vi: "🧠 MemGPT",
		en: "🧠 MemGPT",
		fr: "🧠 MemGPT",
		de: "🧠 MemGPT",
		ru: "🧠 MemGPT",
		zh: "🧠 MemGPT",
		ja: "🧠 MemGPT",
		ko: "🧠 MemGPT"
	},
	"ws.mcp_toggle": {
		vi: "🔧 MCP Tools",
		en: "🔧 MCP Tools",
		fr: "🔧 Outils MCP",
		de: "🔧 MCP-Tools",
		ru: "🔧 MCP-инструменты",
		zh: "🔧 MCP 工具",
		ja: "🔧 MCP ツール",
		ko: "🔧 MCP 도구"
	},
	"ws.attach_doc": {
		vi: "📎 Tài liệu RAG",
		en: "📎 RAG Doc",
		fr: "📎 Doc RAG",
		de: "📎 RAG-Datei",
		ru: "📎 Файл RAG",
		zh: "📎 RAG 文档",
		ja: "📎 RAG 文書",
		ko: "📎 RAG 문서"
	},
	"ws.attach_vision": {
		vi: "🖼️ Ảnh Vision",
		en: "🖼️ Vision Image",
		fr: "🖼️ Image Vision",
		de: "🖼️ Vision-Bild",
		ru: "🖼️ Vision-фото",
		zh: "🖼️ 视觉图片",
		ja: "🖼️ Vision 画像",
		ko: "🖼️ 비전 이미지"
	},
	"ws.schema_toggle": {
		vi: "📐 JSON Schema",
		en: "📐 JSON Schema",
		fr: "📐 JSON Schema",
		de: "📐 JSON Schema",
		ru: "📐 JSON Schema",
		zh: "📐 JSON Schema",
		ja: "📐 JSON Schema",
		ko: "📐 JSON Schema"
	},
	"ws.composer_placeholder": {
		vi: "Hỏi AI, phân tích tài liệu .vaidb hoặc kéo-thả tệp PDF/Word/Excel/Ảnh vào đây (Enter để gửi, Shift+Enter xuống dòng)...",
		en: "Ask AI, query .vaidb knowledge, or drop PDF/Word/Excel/Image files here (Enter to send, Shift+Enter for newline)...",
		fr: "Interrogez l'IA, consultez .vaidb ou déposez PDF/Word/Excel/Images ici (Entrée pour envoyer)...",
		de: "Fragen Sie die KI, durchsuchen Sie .vaidb oder ziehen Sie PDF/Word/Excel/Bilder hierher (Enter zum Senden)...",
		ru: "Спросите ИИ, запросите .vaidb или перетащите PDF/Word/Excel/изображения (Enter — отправка)...",
		zh: "向 AI 提问、检索 .vaidb 知识库，或拖放 PDF/Word/Excel/图片到此（Enter 发送，Shift+Enter 换行）...",
		ja: "AI に質問、.vaidb 検索、または PDF/Word/Excel/画像をドロップ（Enter 送信、Shift+Enter 改行）...",
		ko: "AI에게 질문하거나 .vaidb 검색 또는 PDF/Word/Excel/이미지를 드래그하세요 (Enter 전송, Shift+Enter 줄바꿈)..."
	},
	"ws.send": {
		vi: "🚀 Gửi",
		en: "🚀 Send",
		fr: "🚀 Envoyer",
		de: "🚀 Senden",
		ru: "🚀 Отправить",
		zh: "🚀 发送",
		ja: "🚀 送信",
		ko: "🚀 전송"
	},
	"ws.stop": {
		vi: "⏹ Dừng",
		en: "⏹ Stop",
		fr: "⏹ Arrêter",
		de: "⏹ Stopp",
		ru: "⏹ Стоп",
		zh: "⏹ 停止",
		ja: "⏹ 停止",
		ko: "⏹ 중지"
	},
	"ws.welcome_title": {
		vi: "EvoNet AI Workspace — Suy luận, RAG & DPO trong một giao diện duy nhất",
		en: "EvoNet AI Workspace — Inference, RAG & DPO in one unified workspace",
		fr: "EvoNet AI Workspace — Inférence, RAG & DPO unifiés",
		de: "EvoNet AI Workspace — Inferenz, RAG & DPO vereint",
		ru: "EvoNet AI Workspace — Инференс, RAG и DPO в одном окне",
		zh: "EvoNet AI 工作台 — 推理、RAG 与 DPO 统一工作空间",
		ja: "EvoNet AI ワークスペース — 推論・RAG・DPO を一元化",
		ko: "EvoNet AI 워크스페이스 — 추론, RAG & DPO 통합 공간"
	},
	"ws.welcome_sub": {
		vi: "Gắn tài liệu PDF/Word/Excel trực tiếp, bật tìm kiếm lai ONNX + FTS5 (.vaidb), gọi MCP Tools hoặc chấm 👍/👎 để tự động gom dữ liệu DPO.",
		en: "Attach PDF/Word/Excel directly, toggle hybrid ONNX + FTS5 (.vaidb) search, invoke MCP Tools, or rate 👍/👎 to collect DPO pairs.",
		fr: "Importez PDF/Word/Excel, activez la recherche hybride ONNX + FTS5 (.vaidb), les outils MCP ou évaluez 👍/👎 pour le DPO.",
		de: "Hängen Sie PDF/Word/Excel an, nutzen Sie ONNX + FTS5 (.vaidb) Hybrid-Suche, MCP-Tools oder 👍/👎-Bewertungen für DPO.",
		ru: "Загружайте PDF/Word/Excel, включайте гибридный поиск ONNX + FTS5 (.vaidb), MCP-инструменты и оценки 👍/👎 для DPO.",
		zh: "直接拖放 PDF/Word/Excel、启用 ONNX + FTS5 (.vaidb) 混合检索、调用 MCP 工具，或通过 👍/👎 收集 DPO 数据。",
		ja: "PDF/Word/Excel を直接添付し、ONNX + FTS5 (.vaidb) ハイブリッド検索、MCP ツール、👍/👎 DPO 収集を活用できます。",
		ko: "PDF/Word/Excel을 바로 첨부하고 ONNX + FTS5 (.vaidb) 하이브리드 검색, MCP 도구, 👍/👎 DPO 피드백을 사용하세요."
	},
	"ws.drawer_title": {
		vi: "⚙️ Cấu hình Model, Gateway & Tham số Sinh",
		en: "⚙️ Model, Gateway & Generation Settings",
		fr: "⚙️ Modèle, Passerelle & Paramètres",
		de: "⚙️ Modell-, Gateway- & Generierungsoptionen",
		ru: "⚙️ Настройки модели и генерации",
		zh: "⚙️ 模型、网关与生成参数设置",
		ja: "⚙️ モデル・ゲートウェイ・生成設定",
		ko: "⚙️ 모델, 게이트웨이 및 생성 설정"
	},
	"ws.connect_save": {
		vi: "🔌 Lưu & Kết nối Model",
		en: "🔌 Save & Connect Model",
		fr: "🔌 Enregistrer & Connecter",
		de: "🔌 Speichern & Verbinden",
		ru: "🔌 Сохранить и подключить",
		zh: "🔌 保存并连接模型",
		ja: "🔌 保存して接続",
		ko: "🔌 저장 및 모델 연결"
	},
	"ws.drop_hint": {
		vi: "📂 Thả tệp vào đây để tự nạp vào Kho tri thức .vaidb và bật RAG",
		en: "📂 Drop files here to ingest into .vaidb and auto-enable RAG",
		fr: "📂 Déposez vos fichiers pour les indexer dans .vaidb",
		de: "📂 Dateien hier ablegen, um sie in .vaidb zu indexieren",
		ru: "📂 Перетащите файлы для индексации в .vaidb",
		zh: "📂 拖放文件以自动入库 .vaidb 并开启 RAG",
		ja: "📂 ファイルをドロップして .vaidb へ取り込み・RAG 有効化",
		ko: "📂 파일을 놓으면 .vaidb에 자동 색인되고 RAG가 활성화됩니다"
	},
	"ws.copy": {
		vi: "📋 Copy",
		en: "📋 Copy",
		fr: "📋 Copier",
		de: "📋 Kopieren",
		ru: "📋 Копировать",
		zh: "📋 复制",
		ja: "📋 コピー",
		ko: "📋 복사"
	},
	"ws.rate_up": {
		vi: "👍 Tốt",
		en: "👍 Good",
		fr: "👍 Bien",
		de: "👍 Gut",
		ru: "👍 Хорошо",
		zh: "👍 满意",
		ja: "👍 良い",
		ko: "👍 좋음"
	},
	"ws.rate_down": {
		vi: "👎 Sửa (DPO)",
		en: "👎 Fix (DPO)",
		fr: "👎 Corriger (DPO)",
		de: "👎 Korrigieren (DPO)",
		ru: "👎 Исправить (DPO)",
		zh: "👎 修正 (DPO)",
		ja: "👎 修正 (DPO)",
		ko: "👎 수정 (DPO)"
	},
	"ws.save_dpo": {
		vi: "💾 Lưu cặp DPO",
		en: "💾 Save DPO Pair",
		fr: "💾 Sauver paire DPO",
		de: "💾 DPO-Paar speichern",
		ru: "💾 Сохранить DPO",
		zh: "💾 保存 DPO 对",
		ja: "💾 DPO ペア保存",
		ko: "💾 DPO 쌍 저장"
	},
	"rag.tab.kb": {
		vi: "📚 Kho tri thức .vaidb, ONNX & RAGAS",
		en: "📚 .vaidb Knowledge Base, ONNX & RAGAS",
		fr: "📚 Base .vaidb, ONNX & RAGAS",
		de: "📚 .vaidb Wissensdatenbank, ONNX & RAGAS",
		ru: "📚 База знаний .vaidb, ONNX и RAGAS",
		zh: "📚 .vaidb 知识库、ONNX 与 RAGAS",
		ja: "📚 .vaidb 知識ベース・ONNX・RAGAS",
		ko: "📚 .vaidb 지식베이스, ONNX & RAGAS"
	},
	"rag.tab.graph": {
		vi: "🕸️ GraphRAG & Quản lý DPO",
		en: "🕸️ GraphRAG & DPO Export",
		fr: "🕸️ GraphRAG & Export DPO",
		de: "🕸️ GraphRAG & DPO-Export",
		ru: "🕸️ GraphRAG и экспорт DPO",
		zh: "🕸️ 知识图谱与 DPO 管理",
		ja: "🕸️ GraphRAG・DPO 出力",
		ko: "🕸️ GraphRAG & DPO 내보내기"
	},
	"rag.engine_title": {
		vi: "🧠 Lõi RAG v3: ONNX CPU Embedding, SQLite FTS5 BM25 & Table-Aware Chunking",
		en: "🧠 RAG v3 Engine: ONNX CPU Embedding, SQLite FTS5 BM25 & Table-Aware Chunking",
		fr: "🧠 Moteur RAG v3 : ONNX CPU, SQLite FTS5 BM25 & Chunking Tableaux",
		de: "🧠 RAG v3 Engine: ONNX CPU-Embedding, SQLite FTS5 BM25 & Tabellen-Chunking",
		ru: "🧠 Ядро RAG v3: ONNX CPU, SQLite FTS5 BM25 и табличный чанкинг",
		zh: "🧠 RAG v3 引擎：ONNX CPU 向量、SQLite FTS5 BM25 与表格感知分块",
		ja: "🧠 RAG v3 エンジン：ONNX CPU 埋め込み・SQLite FTS5 BM25・表対応分割",
		ko: "🧠 RAG v3 엔진: ONNX CPU 임베딩, SQLite FTS5 BM25 & 표 인식 청킹"
	},
	"rag.open_workspace": {
		vi: "💬 Hỏi đáp trong AI Workspace",
		en: "💬 Chat in AI Workspace",
		fr: "💬 Ouvrir AI Workspace",
		de: "💬 Im AI Workspace chatten",
		ru: "💬 Открыть в AI Workspace",
		zh: "💬 在 AI 工作台提问",
		ja: "💬 AI ワークスペースで質問",
		ko: "💬 AI 워크스페이스에서 질문"
	},
	"rag.onnx_setup": {
		vi: "⚡ Tải & Kích hoạt ONNX CPU",
		en: "⚡ Setup & Enable ONNX CPU",
		fr: "⚡ Activer ONNX CPU",
		de: "⚡ ONNX CPU aktivieren",
		ru: "⚡ Установить ONNX CPU",
		zh: "⚡ 下载并启用 ONNX CPU",
		ja: "⚡ ONNX CPU を有効化",
		ko: "⚡ ONNX CPU 설치 및 활성화"
	},
	"rag.reindex": {
		vi: "🔄 Re-index .vaidb",
		en: "🔄 Re-index .vaidb",
		fr: "🔄 Réindexer .vaidb",
		de: "🔄 .vaidb neu indizieren",
		ru: "🔄 Переиндексировать .vaidb",
		zh: "🔄 重建 .vaidb 索引",
		ja: "🔄 .vaidb 再インデックス",
		ko: "🔄 .vaidb 재색인"
	},
	"rag.ingest_title": {
		vi: "📥 Nạp Tài liệu (Kéo-thả File/OCR hoặc Văn bản)",
		en: "📥 Ingest Documents (Drag-Drop File/OCR or Text)",
		fr: "📥 Importer des documents (Glisser-déposer / Texte)",
		de: "📥 Dokumente laden (Drag-Drop / OCR / Text)",
		ru: "📥 Загрузка документов (файлы/OCR или текст)",
		zh: "📥 导入文档（拖放文件/OCR 或文本）",
		ja: "📥 文書取り込み（ドラッグ＆ドロップ/OCR/テキスト）",
		ko: "📥 문서 수집 (드래그&드롭 파일/OCR 또는 텍스트)"
	},
	"rag.dropzone": {
		vi: "📂 Kéo-thả hoặc chọn tệp PDF, Word, Excel, PowerPoint, CSV, Markdown, Ảnh OCR...",
		en: "📂 Drop or browse PDF, Word, Excel, PowerPoint, CSV, Markdown, OCR Images...",
		fr: "📂 Déposez ou choisissez PDF, Word, Excel, PPTX, CSV, Markdown, Images OCR...",
		de: "📂 PDF, Word, Excel, PPTX, CSV, Markdown oder OCR-Bilder ablegen/wählen...",
		ru: "📂 Перетащите или выберите PDF, Word, Excel, PPTX, CSV, Markdown, фото OCR...",
		zh: "📂 拖放或选择 PDF、Word、Excel、PPTX、CSV、Markdown、OCR 图片...",
		ja: "📂 PDF / Word / Excel / PPTX / CSV / Markdown / OCR 画像をドロップまたは選択...",
		ko: "📂 PDF, Word, Excel, PPTX, CSV, Markdown, OCR 이미지를 드래그하거나 선택하세요..."
	},
	"rag.btn_ingest": {
		vi: "➕ Nạp vào .vaidb",
		en: "➕ Ingest into .vaidb",
		fr: "➕ Importer dans .vaidb",
		de: "➕ In .vaidb laden",
		ru: "➕ Загрузить в .vaidb",
		zh: "➕ 导入 .vaidb",
		ja: "➕ .vaidb に取り込む",
		ko: "➕ .vaidb에 수집"
	},
	"rag.btn_hnsw": {
		vi: "⚡ Xây Chỉ mục HNSW",
		en: "⚡ Build HNSW Index",
		fr: "⚡ Construire HNSW",
		de: "⚡ HNSW-Index bauen",
		ru: "⚡ Построить HNSW",
		zh: "⚡ 构建 HNSW 索引",
		ja: "⚡ HNSW インデックス構築",
		ko: "⚡ HNSW 인덱스 구축"
	},
	"rag.docs_title": {
		vi: "📂 Thư viện Tài liệu trong Kho .vaidb",
		en: "📂 Document Library (.vaidb)",
		fr: "📂 Bibliothèque de documents (.vaidb)",
		de: "📂 Dokumentenbibliothek (.vaidb)",
		ru: "📂 Библиотека документов (.vaidb)",
		zh: "📂 .vaidb 文档库",
		ja: "📂 ドキュメントライブラリ (.vaidb)",
		ko: "📂 문서 라이브러리 (.vaidb)"
	},
	"rag.docs_filter": {
		vi: "Lọc theo tên tài liệu hoặc định dạng...",
		en: "Filter by document name or format...",
		fr: "Filtrer par nom ou format...",
		de: "Nach Dokumentname oder Format filtern...",
		ru: "Фильтр по имени или формату...",
		zh: "按文档名称或格式筛选...",
		ja: "文書名や形式で絞り込み...",
		ko: "문서 이름 또는 형식 필터..."
	},
	"rag.ask_title": {
		vi: "🔍 Kiểm thử Truy vấn Lai, Trích dẫn & Chấm điểm RAGAS",
		en: "🔍 Hybrid Retrieval Sandbox, Citations & RAGAS Scoring",
		fr: "🔍 Test Recherche Hybride, Citations & RAGAS",
		de: "🔍 Hybrid-Retrieval-Sandbox, Zitate & RAGAS",
		ru: "🔍 Песочница гибридного поиска и RAGAS",
		zh: "🔍 混合检索沙盒、引用核验与 RAGAS 评测",
		ja: "🔍 ハイブリッド検索検証・引用・RAGAS 評価",
		ko: "🔍 하이브리드 검색 테스트, 인용 및 RAGAS 평가"
	},
	"rag.btn_ask": {
		vi: "🔍 Tra cứu & Chấm RAGAS",
		en: "🔍 Query & Score RAGAS",
		fr: "🔍 Interroger & RAGAS",
		de: "🔍 Abfragen & RAGAS",
		ru: "🔍 Поиск и оценка RAGAS",
		zh: "🔍 检索并评分 RAGAS",
		ja: "🔍 検索して RAGAS 評価",
		ko: "🔍 검색 및 RAGAS 평가"
	},
	"rag.citations_header": {
		vi: "📚 Nguồn trích dẫn",
		en: "📚 Citations",
		fr: "📚 Sources citées",
		de: "📚 Quellenangaben",
		ru: "📚 Источники",
		zh: "📚 引用来源",
		ja: "📚 引用元",
		ko: "📚 인용 출처"
	},
	"rag.thinking": {
		vi: "🧠 Quá trình suy luận (<think>)",
		en: "🧠 Reasoning trace (<think>)",
		fr: "🧠 Raisonnement (<think>)",
		de: "🧠 Gedankengang (<think>)",
		ru: "🧠 Ход рассуждений (<think>)",
		zh: "🧠 思考过程 (<think>)",
		ja: "🧠 思考プロセス (<think>)",
		ko: "🧠 추론 과정 (<think>)"
	}
};
function Ve() {
	try {
		let e = document.documentElement.lang?.toLowerCase();
		if (e && ze.has(e)) return e;
		let t = localStorage.getItem("evonet_lang")?.toLowerCase();
		if (t && ze.has(t)) return t;
	} catch {}
	return "vi";
}
function He(e, t = Ve()) {
	let n = Be[e];
	return n && (n[t] || n.en || n.vi) || e;
}
function Ue() {
	let [e, t] = U(() => Ve());
	return ge(() => {
		let e = (e) => {
			let n = e.detail?.lang?.toLowerCase() || Ve();
			ze.has(n) && t(n);
		};
		return window.addEventListener("evonet:lang-changed", e), () => window.removeEventListener("evonet:lang-changed", e);
	}, []), {
		lang: e,
		t: (t) => He(t, e)
	};
}
// src/views/RagStudioView.tsx
function We({ bridge: e = {} }) {
	let { t } = Ue(), [n, r] = U("vaidb"), [i, a] = U(null), [o, s] = U("multilingual-e5-small-int8"), [c, l] = U(!1), [u, d] = U(!1), [f, p] = U("evonet_guide"), [m, h] = U(300), [g, _] = U("EvoNet-Studio là nền tảng LLMOps được phát triển trên framework vietnamese-ai v31.3.0. Hệ thống sử dụng KhoTriThucVAIDB hỗ trợ tìm kiếm lai HNSW và đánh giá RAGAS."), [v, y] = U("Sẵn sàng..."), [b, x] = U(!1), [C, w] = U(!1), T = G(null), [E, D] = U([]), [O, ee] = U(""), [k, A] = U(""), [te, j] = U([]), [M, N] = U(!1), [P, ne] = U("EvoNet-Studio sử dụng kho tri thức nào?"), [re, F] = U(3), [ie, ae] = U(!1), [I, oe] = U(null), [L, se] = U(null), [R, ce] = U([]), [le, ue] = U("mac_dinh"), [z, B] = U("Sẵn sàng xuất dữ liệu DPO từ các đánh giá 👍/👎 trong AI Workspace..."), [de, fe] = U("outputs/workspace_dpo_dataset.jsonl"), pe = G(null), V = ve((t, n = "info") => {
		e.toast ? e.toast(t, n) : Ae(t, n);
	}, [e]), H = ve(async () => {
		try {
			let [e, t, n, r] = await Promise.all([
				J("/api/rag/stats"),
				J("/api/rag/documents"),
				J("/api/rag/graph"),
				J("/api/workspaces")
			]);
			y(JSON.stringify(e, null, 2)), e?.embedding_status && a(e.embedding_status), D(t.documents || []), se(n);
			let i = r.workspaces || [];
			ce(i), i.length > 0 && !i.some((e) => (e.ma_workspace || e.id) === le) && ue(i[0].ma_workspace || i[0].id || "mac_dinh");
		} catch (e) {
			V(e instanceof Error ? e.message : String(e), "error");
		}
	}, [V, le]);
	ge(() => {
		H();
	}, [H]), ge(() => {
		n === "graph-dpo" && L && pe.current && e.drawKnowledgeGraph && e.drawKnowledgeGraph(pe.current, L);
	}, [
		n,
		L,
		e
	]);
	let me = async () => {
		l(!0);
		try {
			let e = await Y("/api/rag/embedding/setup", {
				preset_or_path: o,
				auto_reindex: !0
			});
			y(JSON.stringify(e, null, 2)), e.embedding_status && a(e.embedding_status), V(`Đã kích hoạt ONNX CPU Embedding (${o})!`, "ok"), await H();
		} catch (e) {
			V(e instanceof Error ? e.message : String(e), "error");
		} finally {
			l(!1);
		}
	}, he = async () => {
		d(!0);
		try {
			let e = await Y("/api/rag/reindex", {});
			y(JSON.stringify(e, null, 2)), e.embedding_status && a(e.embedding_status), V(`Đã Re-index ${e.reindexed_chunks ?? 0} chunks (${e.dim ?? "?"}d) & đồng bộ FTS5!`, "ok"), await H();
		} catch (e) {
			V(e instanceof Error ? e.message : String(e), "error");
		} finally {
			d(!1);
		}
	}, W = async () => {
		try {
			let e = await Y("/api/rag/ingest-text", {
				doc_id: f.trim() || "evonet_doc",
				text: g,
				max_chars: Number(m) || 300
			});
			y(JSON.stringify(e, null, 2)), V(`Đã nạp ${e.chunks ?? 0} chunks vào .vaidb!`, "ok"), await H();
		} catch (e) {
			V(e instanceof Error ? e.message : String(e), "error");
		}
	}, ye = async (e) => {
		let t = Array.from(e);
		if (t.length) {
			w(!0);
			try {
				for (let e of t) {
					let t = new FormData();
					t.append("file", e), t.append("chunk_size", String(Number(m) || 300));
					let n = await Oe("/api/rag/upload", t);
					y(JSON.stringify(n, null, 2)), V(`Đã nạp tệp ${e.name} (${n.format || "file"}${n.ocr_used ? " • OCR" : ""}, ${n.chunks ?? 0} chunks)!`, "ok");
				}
				await H();
			} catch (e) {
				V(e instanceof Error ? e.message : String(e), "error");
			} finally {
				w(!1), T.current && (T.current.value = "");
			}
		}
	}, be = async () => {
		try {
			let e = await Y("/api/rag/build-hnsw", {});
			y(JSON.stringify(e, null, 2)), V("Đã xây dựng chỉ mục HNSW bền vững!", "ok");
		} catch (e) {
			V(e instanceof Error ? e.message : String(e), "error");
		}
	}, xe = async (e) => {
		A(e), N(!0);
		try {
			let t = await J(`/api/rag/documents/${encodeURIComponent(e)}/chunks?limit=50`);
			j(t.chunks || []);
		} catch (e) {
			V(e instanceof Error ? e.message : String(e), "error");
		} finally {
			N(!1);
		}
	}, Se = async (t) => {
		if (!e.uiConfirm || await e.uiConfirm(`Xác nhận xóa tài liệu '${t}' cùng toàn bộ vector chunks khỏi .vaidb?`, { danger: !0 })) try {
			let e = await De(`/api/rag/documents/${encodeURIComponent(t)}`);
			V(`Đã xóa '${t}' (${e.deleted_chunks ?? 0} chunks)!`, "ok"), k === t && (A(""), j([])), await H();
		} catch (e) {
			V(e instanceof Error ? e.message : String(e), "error");
		}
	}, Ce = async () => {
		ae(!0);
		try {
			let e = await Y("/api/rag/query", {
				question: P,
				top_k: Number(re) || 3,
				evaluate_ragas: !0
			});
			oe(e);
		} catch (e) {
			V(e instanceof Error ? e.message : String(e), "error");
		} finally {
			ae(!1);
		}
	}, we = () => {
		window.evoUI?.setPendingWorkspaceIntent({ enableRag: !0 }), e.navigate ? e.navigate("playground") : window.evoApp?.navigate && window.evoApp.navigate("playground");
	}, Te = async () => {
		try {
			let e = await Y("/api/workspaces/export-dpo", { workspace_id: le || null });
			B(JSON.stringify(e, null, 2)), e.duong_dan && fe(e.duong_dan), V("Đã xuất DPO dataset từ Workspace!", "ok");
		} catch (e) {
			V(e instanceof Error ? e.message : String(e), "error");
		}
	}, K = _e(() => {
		let e = O.trim().toLowerCase();
		return e ? E.filter((t) => t.doc_id.toLowerCase().includes(e) || String(t.format || "").toLowerCase().includes(e)) : E;
	}, [E, O]), Ee = _e(() => I ? Array.isArray(I.citations) && I.citations.length > 0 ? I.citations : (I.sources || []).map((e, t) => ({
		index: t + 1,
		doc_id: e.metadata?.ma_tai_lieu || e.metadata?.filename || e.ma || `chunk_${t + 1}`,
		page: e.metadata?.page,
		score: e.diem,
		text: e.metadata?.noi_dung || e.noi_dung || e.text || ""
	})) : [], [I]), q = i?.mode === "dense", X = I?.ragas || {};
	return /* @__PURE__ */ Z("div", {
		class: "u-rag-root",
		"data-preact-root": "1",
		children: [
			/* @__PURE__ */ Z("div", {
				class: "u-rag-toprow",
				children: [/* @__PURE__ */ Z("div", {
					class: "subtabs",
					role: "tablist",
					children: [/* @__PURE__ */ Z("button", {
						type: "button",
						role: "tab",
						"aria-selected": n === "vaidb" ? "true" : "false",
						"aria-controls": "sub-vaidb",
						class: `subtab-btn${n === "vaidb" ? " active" : ""}`,
						"data-sub": "vaidb",
						onClick: () => r("vaidb"),
						children: t("rag.tab.kb")
					}), /* @__PURE__ */ Z("button", {
						type: "button",
						role: "tab",
						"aria-selected": n === "graph-dpo" ? "true" : "false",
						"aria-controls": "sub-graph-dpo",
						class: `subtab-btn${n === "graph-dpo" ? " active" : ""}`,
						"data-sub": "graph-dpo",
						onClick: () => r("graph-dpo"),
						children: t("rag.tab.graph")
					})]
				}), /* @__PURE__ */ Z("button", {
					type: "button",
					class: "btn btn-sm btn-ok",
					id: "btn-rag-open-workspace",
					onClick: we,
					children: t("rag.open_workspace")
				})]
			}),
			/* @__PURE__ */ Z("div", {
				class: `subpanel${n === "vaidb" ? " active" : ""}`,
				id: "sub-vaidb",
				role: "tabpanel",
				"aria-hidden": n === "vaidb" ? "false" : "true",
				children: [
					/* @__PURE__ */ Z("div", {
						class: "card u-rag-engine-card",
						id: "rag-embed-card",
						children: [
							/* @__PURE__ */ Z("div", {
								class: "u-card-head",
								children: [/* @__PURE__ */ Z("h3", { children: t("rag.engine_title") }), /* @__PURE__ */ Z("div", {
									class: "u-badge-row",
									id: "rag-embed-badges",
									children: i ? /* @__PURE__ */ Z(S, { children: [
										/* @__PURE__ */ Z(Q, {
											tone: q ? "ok" : "warn",
											children: q ? `🧠 ${i.provider || "dense"}: ${i.model_id || i.backend || "dense"} (${i.dim ?? "?"}d)` : `⚠️ Hash Fallback (${i.dim ?? 384}d)`
										}),
										/* @__PURE__ */ Z(Q, {
											tone: i.fts5_enabled ? "info" : "warn",
											children: i.fts5_enabled ? `⚡ SQLite FTS5 BM25 (${i.fts5_chunk_count ?? 0} chunks)` : "BM25 Fallback"
										}),
										/* @__PURE__ */ Z(Q, {
											tone: "info",
											children: "📑 Table-Aware"
										}),
										i.reindex_required && /* @__PURE__ */ Z(Q, {
											tone: "danger",
											children: "🔄 Cần Re-index"
										})
									] }) : /* @__PURE__ */ Z(Q, {
										tone: "info",
										children: "⏳ Checking..."
									})
								})]
							}),
							/* @__PURE__ */ Z("p", {
								class: "subtitle u-rag-embed-msg",
								id: "rag-embed-msg",
								children: i?.warning ? i.warning : i ? `Đang chạy nhúng ngữ nghĩa thực (${i.backend || i.model_id}, ${i.dim} chiều) kết hợp SQLite FTS5 BM25 không giới hạn số chunk & Table-Aware Chunking.` : "Đang kiểm tra trạng thái bộ nhúng..."
							}),
							/* @__PURE__ */ Z("div", {
								class: "u-rag-engine-controls",
								children: [
									/* @__PURE__ */ Z("div", { children: [/* @__PURE__ */ Z("label", {
										for: "rag-onnx-preset",
										children: "Mô hình ONNX CPU INT8 (Không cần GPU/PyTorch)"
									}), /* @__PURE__ */ Z("select", {
										id: "rag-onnx-preset",
										value: o,
										onChange: (e) => s(e.currentTarget.value),
										children: [
											/* @__PURE__ */ Z("option", {
												value: "multilingual-e5-small-int8",
												children: "Multilingual E5-Small INT8 (384d • ~129MB • Khuyến nghị VN)"
											}),
											/* @__PURE__ */ Z("option", {
												value: "minilm-l12-v2-int8",
												children: "Multilingual MiniLM-L12-v2 INT8 (384d • ~129MB)"
											}),
											/* @__PURE__ */ Z("option", {
												value: "bge-m3-int8",
												children: "BAAI BGE-M3 INT8 (1024d • ~558MB • Chính xác cao)"
											})
										]
									})] }),
									/* @__PURE__ */ Z("button", {
										type: "button",
										class: "btn btn-ok",
										id: "btn-rag-onnx-setup",
										disabled: c,
										onClick: () => void me(),
										children: c ? "⏳ Đang tải & nạp ONNX CPU..." : t("rag.onnx_setup")
									}),
									/* @__PURE__ */ Z("button", {
										type: "button",
										class: `btn ${i?.reindex_required ? "btn-ok" : "btn-outline"}`,
										id: "btn-rag-reindex",
										disabled: u,
										onClick: () => void he(),
										children: u ? "⏳ Đang Re-index..." : t("rag.reindex")
									})
								]
							})
						]
					}),
					/* @__PURE__ */ Z("div", {
						class: "grid-2 u-rag-main-grid",
						children: [/* @__PURE__ */ Z("div", {
							class: "card",
							children: [
								/* @__PURE__ */ Z("h3", { children: t("rag.ingest_title") }),
								/* @__PURE__ */ Z("div", {
									class: `u-dropzone${b ? " is-dragging" : ""}`,
									onDragOver: (e) => {
										e.preventDefault(), x(!0);
									},
									onDragLeave: () => x(!1),
									onDrop: (e) => {
										e.preventDefault(), x(!1), e.dataTransfer?.files?.length && ye(e.dataTransfer.files);
									},
									onClick: () => T.current?.click(),
									children: [/* @__PURE__ */ Z("input", {
										ref: T,
										type: "file",
										id: "rag-file",
										class: "u-sr-file",
										multiple: !0,
										accept: ".pdf,.docx,.xlsx,.pptx,.csv,.tsv,.txt,.md,.json,.jsonl,.png,.jpg,.jpeg,.webp",
										onChange: (e) => {
											let t = e.currentTarget.files;
											t && t.length && ye(t);
										}
									}), /* @__PURE__ */ Z("div", {
										class: "u-dropzone-text",
										children: C ? "⏳ Đang trích xuất & lập chỉ mục..." : t("rag.dropzone")
									})]
								}),
								/* @__PURE__ */ Z("div", {
									class: "form-row u-mt-sm",
									children: [/* @__PURE__ */ Z("div", { children: [/* @__PURE__ */ Z("label", {
										for: "rag-doc-id",
										children: "Mã tài liệu"
									}), /* @__PURE__ */ Z("input", {
										type: "text",
										id: "rag-doc-id",
										value: f,
										onInput: (e) => p(e.currentTarget.value)
									})] }), /* @__PURE__ */ Z("div", { children: [/* @__PURE__ */ Z("label", {
										for: "rag-chunk",
										children: "Chunk Size"
									}), /* @__PURE__ */ Z("input", {
										type: "number",
										id: "rag-chunk",
										min: 50,
										max: 2e3,
										value: m,
										onInput: (e) => h(Number(e.currentTarget.value) || 300)
									})] })]
								}),
								/* @__PURE__ */ Z("div", {
									class: "field",
									children: [/* @__PURE__ */ Z("label", {
										for: "rag-text",
										children: "Hoặc dán văn bản trực tiếp"
									}), /* @__PURE__ */ Z("textarea", {
										id: "rag-text",
										rows: 3,
										value: g,
										onInput: (e) => _(e.currentTarget.value)
									})]
								}),
								/* @__PURE__ */ Z("div", {
									class: "btn-row",
									children: [
										/* @__PURE__ */ Z("button", {
											type: "button",
											class: "btn btn-ok",
											id: "btn-rag-ingest",
											onClick: () => void W(),
											children: t("rag.btn_ingest")
										}),
										/* @__PURE__ */ Z("button", {
											type: "button",
											class: "btn btn-outline",
											id: "btn-rag-hnsw",
											onClick: () => void be(),
											children: t("rag.btn_hnsw")
										}),
										/* @__PURE__ */ Z("button", {
											type: "button",
											class: "btn btn-outline",
											id: "btn-rag-stats",
											onClick: () => void H(),
											children: "📊 Refresh"
										})
									]
								}),
								/* @__PURE__ */ Z("details", {
									class: "raw-json u-mt-sm",
									children: [/* @__PURE__ */ Z("summary", { children: "Xem log trạng thái kho .vaidb" }), /* @__PURE__ */ Z("div", {
										class: "console u-console-sm",
										id: "rag-status",
										children: v
									})]
								})
							]
						}), /* @__PURE__ */ Z("div", {
							class: "card",
							children: [
								/* @__PURE__ */ Z("div", {
									class: "u-card-head",
									children: [/* @__PURE__ */ Z("h3", { children: [
										t("rag.docs_title"),
										" ",
										/* @__PURE__ */ Z(Q, {
											tone: "info",
											compact: !0,
											children: E.length
										})
									] }), /* @__PURE__ */ Z("button", {
										type: "button",
										class: "btn btn-sm btn-outline",
										id: "btn-rag-docs-refresh",
										onClick: () => void H(),
										children: "🔄"
									})]
								}),
								/* @__PURE__ */ Z("div", {
									class: "field u-mb-sm",
									children: /* @__PURE__ */ Z("input", {
										type: "search",
										id: "rag-docs-search",
										placeholder: t("rag.docs_filter"),
										value: O,
										onInput: (e) => ee(e.currentTarget.value)
									})
								}),
								/* @__PURE__ */ Z("div", {
									class: "table-wrap u-table-scroll",
									children: /* @__PURE__ */ Z("table", { children: [/* @__PURE__ */ Z("thead", { children: /* @__PURE__ */ Z("tr", { children: [
										/* @__PURE__ */ Z("th", { children: "Mã tài liệu / Tệp" }),
										/* @__PURE__ */ Z("th", { children: "Định dạng" }),
										/* @__PURE__ */ Z("th", { children: "Chunks" }),
										/* @__PURE__ */ Z("th", { children: "Size" }),
										/* @__PURE__ */ Z("th", {
											class: "u-ta-right",
											children: "Thao tác"
										})
									] }) }), /* @__PURE__ */ Z("tbody", {
										id: "rag-docs-tbody",
										children: K.length === 0 ? /* @__PURE__ */ Z("tr", { children: /* @__PURE__ */ Z("td", {
											colSpan: 5,
											class: "u-table-empty",
											children: "Chưa có tài liệu nào khớp bộ lọc. Hãy kéo-thả tệp hoặc nạp văn bản ở bên trái."
										}) }) : K.map((e) => {
											let t = e.size_bytes ? `${Math.max(1, Math.round(e.size_bytes / 1024))} KB` : "-";
											return /* @__PURE__ */ Z("tr", {
												class: k === e.doc_id ? "u-row-selected" : "",
												children: [
													/* @__PURE__ */ Z("td", { children: /* @__PURE__ */ Z("code", { children: e.doc_id }) }),
													/* @__PURE__ */ Z("td", { children: [
														/* @__PURE__ */ Z(Q, {
															tone: "info",
															compact: !0,
															children: String(e.format || "text").toUpperCase()
														}),
														" ",
														e.ocr_used && /* @__PURE__ */ Z(Q, {
															tone: "warn",
															compact: !0,
															children: "OCR"
														})
													] }),
													/* @__PURE__ */ Z("td", { children: /* @__PURE__ */ Z("strong", { children: e.chunks }) }),
													/* @__PURE__ */ Z("td", { children: /* @__PURE__ */ Z("small", {
														class: "u-muted",
														children: t
													}) }),
													/* @__PURE__ */ Z("td", {
														class: "u-ta-right u-nowrap",
														children: [
															/* @__PURE__ */ Z("button", {
																type: "button",
																class: "btn btn-sm btn-outline",
																onClick: () => void xe(e.doc_id),
																children: "👁️ Chunks"
															}),
															" ",
															/* @__PURE__ */ Z("button", {
																type: "button",
																class: "btn btn-sm btn-danger",
																onClick: () => void Se(e.doc_id),
																children: "🗑️"
															})
														]
													})
												]
											}, e.doc_id);
										})
									})] })
								}),
								k && /* @__PURE__ */ Z("div", {
									class: "u-chunk-inspector",
									id: "rag-chunks-viewer",
									children: [/* @__PURE__ */ Z("div", {
										class: "u-card-head",
										children: [/* @__PURE__ */ Z("strong", {
											id: "rag-chunks-title",
											class: "u-accent-text",
											children: [
												"👁️ Chunks: ",
												k,
												" (",
												te.length,
												")"
											]
										}), /* @__PURE__ */ Z("button", {
											type: "button",
											class: "btn btn-sm btn-outline",
											id: "btn-rag-chunks-close",
											onClick: () => {
												A(""), j([]);
											},
											children: "✕"
										})]
									}), /* @__PURE__ */ Z("div", {
										class: "u-chunk-list",
										id: "rag-chunks-body",
										"data-no-i18n": "1",
										children: M ? /* @__PURE__ */ Z("div", {
											class: "subtitle",
											children: "⏳ Đang tải chunks..."
										}) : te.length === 0 ? /* @__PURE__ */ Z("div", {
											class: "subtitle",
											children: "(Không có chunk)"
										}) : te.map((e) => /* @__PURE__ */ Z("div", {
											class: "u-chunk-card",
											children: [/* @__PURE__ */ Z("div", {
												class: "u-chunk-meta",
												children: [
													/* @__PURE__ */ Z(Q, {
														tone: "info",
														compact: !0,
														children: ["#", e.index]
													}),
													e.page && /* @__PURE__ */ Z(Q, {
														tone: "ok",
														compact: !0,
														children: ["Trang ", e.page]
													}),
													e.has_table && /* @__PURE__ */ Z(Q, {
														tone: "warn",
														compact: !0,
														children: "📊 Bảng"
													}),
													e.section_path && /* @__PURE__ */ Z("span", {
														class: "u-chunk-sec",
														children: ["Mục: ", e.section_path]
													}),
													/* @__PURE__ */ Z("span", {
														class: "u-muted u-ml-auto",
														children: [e.char_count, " ký tự"]
													})
												]
											}), /* @__PURE__ */ Z("pre", {
												class: "u-chunk-text",
												children: e.text
											})]
										}, e.index))
									})]
								})
							]
						})]
					}),
					/* @__PURE__ */ Z("div", {
						class: "card",
						children: [
							/* @__PURE__ */ Z("h3", { children: t("rag.ask_title") }),
							/* @__PURE__ */ Z("div", {
								class: "u-rag-ask-row",
								children: [
									/* @__PURE__ */ Z("div", { children: [/* @__PURE__ */ Z("label", {
										for: "rag-q",
										children: "Câu hỏi kiểm thử kho tài liệu"
									}), /* @__PURE__ */ Z("input", {
										type: "text",
										id: "rag-q",
										value: P,
										onInput: (e) => ne(e.currentTarget.value),
										onKeyDown: (e) => {
											e.key === "Enter" && Ce();
										}
									})] }),
									/* @__PURE__ */ Z("div", { children: [/* @__PURE__ */ Z("label", {
										for: "rag-topk",
										children: "Top-K"
									}), /* @__PURE__ */ Z("input", {
										type: "number",
										id: "rag-topk",
										min: 1,
										max: 10,
										value: re,
										onInput: (e) => F(Number(e.currentTarget.value) || 3)
									})] }),
									/* @__PURE__ */ Z("button", {
										type: "button",
										class: "btn btn-ok",
										id: "btn-rag-ask",
										disabled: ie,
										onClick: () => void Ce(),
										children: ie ? "⏳..." : t("rag.btn_ask")
									})
								]
							}),
							/* @__PURE__ */ Z("div", {
								id: "rag-visual",
								class: "u-mt-md",
								children: I && /* @__PURE__ */ Z(S, { children: [
									/* @__PURE__ */ Z("div", {
										class: "surface-box u-mb-md",
										children: [/* @__PURE__ */ Z("div", {
											class: "u-badge-row u-mb-sm",
											children: [
												I.embedding_status?.mode === "dense" && /* @__PURE__ */ Z(Q, {
													tone: "ok",
													children: ["🧠 ", I.embedding_status.model_id || I.embedding_status.backend]
												}),
												I.lexical_engine === "sqlite_fts5_bm25" && /* @__PURE__ */ Z(Q, {
													tone: "info",
													children: "⚡ Hybrid RRF + SQLite FTS5"
												}),
												I.citation_verification && /* @__PURE__ */ Z(Q, {
													tone: I.citation_verification.citation_status === "verified" ? "ok" : I.citation_verification.citation_status === "partial" ? "warn" : "danger",
													children: [
														"🔍 Trích dẫn: ",
														I.citation_verification.citation_status,
														" (",
														Math.round((I.citation_verification.grounded_ratio || 0) * 100),
														"%)"
													]
												}),
												Array.isArray(I.graph_context) && I.graph_context.length > 0 && /* @__PURE__ */ Z(Q, {
													tone: "info",
													children: [
														"🕸️ GraphRAG: ",
														I.graph_context.length,
														" bộ ba"
													]
												})
											]
										}), /* @__PURE__ */ Z(Le, {
											text: I.answer || "Không có phản hồi.",
											thinkingLabel: t("rag.thinking")
										})]
									}),
									/* @__PURE__ */ Z("div", {
										class: "metric-grid",
										children: [
											/* @__PURE__ */ Z(Ne, {
												label: "Tổng điểm RAGAS",
												value: X.diem_ragas ?? X.ragas_score
											}),
											/* @__PURE__ */ Z(Ne, {
												label: "Faithfulness",
												value: X.do_trung_thuc ?? X.faithfulness
											}),
											/* @__PURE__ */ Z(Ne, {
												label: "Answer Relevancy",
												value: X.do_lien_quan_tra_loi ?? X.answer_relevancy
											}),
											/* @__PURE__ */ Z(Ne, {
												label: "Context Precision",
												value: X.do_chinh_xac_ngu_canh ?? X.context_precision
											}),
											/* @__PURE__ */ Z(Ne, {
												label: "Context Recall",
												value: X.do_phu_ngu_canh ?? X.context_recall
											})
										]
									}),
									/* @__PURE__ */ Z(Re, {
										citations: Ee,
										headerLabel: t("rag.citations_header")
									})
								] })
							}),
							/* @__PURE__ */ Z("details", {
								class: "raw-json u-mt-sm",
								children: [/* @__PURE__ */ Z("summary", { children: "Xem Raw JSON phản hồi RAG & RAGAS" }), /* @__PURE__ */ Z("div", {
									class: "console u-console-sm",
									id: "rag-answer",
									children: I ? JSON.stringify(I, null, 2) : "Kết quả trả lời, nguồn trích dẫn và điểm RAGAS sẽ xuất hiện tại đây..."
								})]
							})
						]
					})
				]
			}),
			/* @__PURE__ */ Z("div", {
				class: `subpanel${n === "graph-dpo" ? " active" : ""}`,
				id: "sub-graph-dpo",
				role: "tabpanel",
				"aria-hidden": n === "graph-dpo" ? "false" : "true",
				children: /* @__PURE__ */ Z("div", {
					class: "grid-2",
					children: [/* @__PURE__ */ Z("div", {
						class: "card",
						children: [/* @__PURE__ */ Z("div", {
							class: "u-card-head",
							children: [/* @__PURE__ */ Z("h3", { children: "🕸️ Đồ thị Tri thức Thực (GraphExtractor + NetworkXStore)" }), /* @__PURE__ */ Z("button", {
								type: "button",
								class: "btn btn-sm btn-outline",
								id: "btn-reload-graph",
								onClick: () => void H(),
								children: "🔄 Vẽ lại"
							})]
						}), /* @__PURE__ */ Z("canvas", {
							ref: pe,
							id: "rag-graph-canvas",
							class: "chart-canvas",
							width: 560,
							height: 310
						})]
					}), /* @__PURE__ */ Z("div", {
						class: "card",
						children: [
							/* @__PURE__ */ Z("h3", { children: "📦 Xuất DPO Dataset từ AI Workspace (SQLite)" }),
							/* @__PURE__ */ Z("p", {
								class: "subtitle u-mb-md",
								children: [
									"Toàn bộ cuộc trò chuyện Workspace & đánh giá 👍/👎/✏️ Sửa đã được hợp nhất về ",
									/* @__PURE__ */ Z("strong", { children: "AI Workspace" }),
									" để tránh trùng lặp giao diện. Bạn có thể xuất dữ liệu DPO trực tiếp tại đây hoặc ngay trong thanh bên của AI Workspace."
								]
							}),
							R.length === 0 ? /* @__PURE__ */ Z(Pe, {
								icon: "🗂️",
								title: "Chưa có Workspace SQLite",
								subtitle: "Mở AI Workspace → chế độ Workspace DPO để tạo phiên hỏi đáp có lưu đánh giá.",
								action: /* @__PURE__ */ Z("button", {
									type: "button",
									class: "btn btn-ok btn-sm",
									onClick: we,
									children: t("rag.open_workspace")
								})
							}) : /* @__PURE__ */ Z(S, { children: [
								/* @__PURE__ */ Z("div", {
									class: "field",
									children: [/* @__PURE__ */ Z("label", {
										for: "rag-dpo-ws",
										children: "Chọn Workspace nguồn"
									}), /* @__PURE__ */ Z("select", {
										id: "rag-dpo-ws",
										value: le,
										onChange: (e) => ue(e.currentTarget.value),
										children: R.map((e) => {
											let t = e.ma_workspace || e.id || "mac_dinh";
											return /* @__PURE__ */ Z("option", {
												value: t,
												children: [
													e.ten || e.name || t,
													" (",
													t,
													")"
												]
											}, t);
										})
									})]
								}),
								/* @__PURE__ */ Z("div", {
									class: "btn-row",
									children: [
										/* @__PURE__ */ Z("button", {
											type: "button",
											class: "btn btn-ok btn-sm",
											onClick: () => void Te(),
											children: "📦 Xuất DPO từ Feedback"
										}),
										/* @__PURE__ */ Z("button", {
											type: "button",
											class: "btn btn-outline btn-sm",
											onClick: () => e.downloadFile && void e.downloadFile(de),
											children: "⬇️ Tải file DPO"
										}),
										/* @__PURE__ */ Z("button", {
											type: "button",
											class: "btn btn-outline btn-sm",
											onClick: we,
											children: t("rag.open_workspace")
										})
									]
								}),
								/* @__PURE__ */ Z("div", {
									class: "console u-console-sm u-mt-sm",
									children: z
								})
							] })
						]
					})]
				})
			})
		]
	});
}
// src/views/UnifiedWorkspaceView.tsx
var Ge = {
	summary: {
		label: "📋 Tóm tắt",
		name: "document_summary",
		schema: JSON.stringify({
			type: "object",
			required: [
				"title",
				"key_points",
				"action_items"
			],
			properties: {
				title: { type: "string" },
				key_points: {
					type: "array",
					items: { type: "string" }
				},
				action_items: {
					type: "array",
					items: { type: "string" }
				}
			},
			additionalProperties: !1
		}, null, 2)
	},
	contract: {
		label: "📄 Hợp đồng",
		name: "contract_extract",
		schema: JSON.stringify({
			type: "object",
			required: [
				"parties",
				"effective_date",
				"risk_level",
				"risks"
			],
			properties: {
				parties: {
					type: "array",
					items: { type: "string" }
				},
				effective_date: { type: "string" },
				risk_level: {
					type: "string",
					enum: [
						"low",
						"medium",
						"high"
					]
				},
				risks: {
					type: "array",
					items: { type: "string" }
				}
			}
		}, null, 2)
	},
	nd13: {
		label: "🛡️ Rủi ro NĐ13",
		name: "nd13_compliance",
		schema: JSON.stringify({
			type: "object",
			required: [
				"compliant",
				"pii_detected",
				"recommendations"
			],
			properties: {
				compliant: { type: "boolean" },
				pii_detected: {
					type: "array",
					items: { type: "string" }
				},
				recommendations: {
					type: "array",
					items: { type: "string" }
				}
			}
		}, null, 2)
	}
}, Ke = {
	general: {
		label: "🤖 Trợ lý đa năng",
		prompt: "Bạn là trợ lý AI chuyên nghiệp, trả lời chính xác, rõ ràng và súc tích bằng Markdown."
	},
	coder: {
		label: "💻 Lập trình viên",
		prompt: "Bạn là kỹ sư phần mềm cao cấp. Viết mã sạch, an toàn, có chú thích ngắn gọn và giải thích giải pháp rõ ràng."
	},
	reasoning: {
		label: "🧠 Suy luận sâu",
		prompt: "Hãy suy luận từng bước thật chặt chẽ, kiểm chứng logic và trình bày kết luận rõ ràng."
	},
	translate: {
		label: "🌐 Dịch thuật",
		prompt: "Bạn là biên dịch viên chuyên nghiệp. Dịch tự nhiên, chuẩn thuật ngữ chuyên ngành và giữ nguyên ngữ cảnh."
	},
	summarize: {
		label: "📄 Tóm tắt",
		prompt: "Tóm tắt nội dung thành các gạch đầu dòng ngắn gọn, nổi bật các ý chính và con số quan trọng."
	},
	rag: {
		label: "📚 Hỏi đáp RAG",
		prompt: "Trả lời trung thực dựa trên tài liệu nội bộ RAG được cung cấp và nêu rõ nguồn trích dẫn [1], [2].",
		enableRag: !0
	}
};
function qe(e, t) {
	let n = e.trim();
	if (!n) return t;
	let r = Number(n);
	return Number.isFinite(r) ? r : t;
}
function Je({ bridge: e = {} }) {
	let { t } = Ue(), n = typeof window < "u" && window.evoEdition === "Enterprise", [r, i] = U("unified-chat"), a = G(null), o = G(!1), [s, c] = U(!0), [l, u] = U("chat"), [d, f] = U(""), [p, m] = U([]), [h, g] = U(""), [_, v] = U([]), [y, b] = U("mac_dinh"), [x, C] = U([]), [w, T] = U(""), [E, D] = U(""), [O, ee] = U("outputs/workspace_dpo_dataset.jsonl"), [k, A] = U([]), [te, j] = U(() => e.initialPrompt?.starter_message || ""), [M, N] = U(!1), P = G(null), ne = G(null), [re, F] = U(null), [ie, ae] = U(""), [I, oe] = U(() => !!e.initialEnableRag), [L, se] = U(!1), [R, ce] = U(!1), [le, ue] = U([]), [z, B] = U(""), [de, fe] = U(null), [pe, V] = U(!1), [H, me] = U(!1), he = G(null), [W, ye] = U([]), be = G(null), [xe, Se] = U(!1), [Ce, we] = U("document_summary"), [Te, K] = U(Ge.summary.schema), [Ee, q] = U(!1), [X, Me] = U(!1), [Ne, Pe] = U([]), [Fe, Ie] = U("general"), [ze, Be] = U({
		backend: "edge",
		model: "micro-core-edge"
	}), [Ve, He] = U("edge"), [We, Je] = U("micro-core-edge"), [Ye, Xe] = U(""), [Ze, Qe] = U(""), [$e, et] = U(() => e.initialPrompt?.system_prompt || Ke.general.prompt), [tt, nt] = U("0.7"), [rt, it] = U("0.9"), [at, ot] = U("1024"), [st, ct] = U("1.1"), [lt, ut] = U(!1), $ = ve((t, n = "info") => {
		e.toast ? e.toast(t, n) : Ae(t, n);
	}, [e]);
	ge(() => () => {
		if (P.current) try {
			P.current.abort();
		} catch {}
	}, []), ge(() => {
		ne.current?.scrollIntoView({
			behavior: "smooth",
			block: "end"
		});
	}, [k.length, M]), ge(() => {
		r === "model-runner" && a.current && !o.current && e.renderModelRunnerLab && (o.current = !0, e.renderModelRunnerLab(a.current));
	}, [r, e]);
	let dt = ve(async () => {
		try {
			let e = await J("/api/chat/sessions");
			m(e.sessions || []);
		} catch {}
	}, []), ft = ve(async () => {
		try {
			let e = (await J("/api/workspaces")).workspaces || [];
			v(e);
			let t = e.find((e) => (e.ma_workspace || e.id) === y)?.ma_workspace || e[0]?.ma_workspace || e[0]?.id || "mac_dinh";
			b(t);
			let n = await J(`/api/workspaces/sessions?workspace_id=${encodeURIComponent(t)}`);
			C(n.sessions || []);
		} catch {}
	}, [y]), pt = ve(async () => {
		try {
			let e = await J("/api/rag/stats");
			fe(e);
		} catch {}
	}, []);
	ge(() => {
		let t = !0;
		return (async () => {
			try {
				let [n, r] = await Promise.all([J("/api/chat/config"), J("/api/prompts").catch(() => ({ prompts: [] }))]);
				if (!t) return;
				let i = n.config || {}, a = n.loaded || {};
				Be({
					backend: a.backend && a.backend !== "none" ? a.backend : i.backend || "edge",
					model: a.model || i.model_path || "micro-core-edge",
					lora_path: a.lora_path || ""
				}), i.backend && He(i.backend), i.model_path && Je(i.model_path), i.base_url && Xe(i.base_url), i.system_prompt && !e.initialPrompt?.system_prompt && et(i.system_prompt), i.temperature !== void 0 && nt(String(i.temperature)), i.max_tokens !== void 0 && ot(String(i.max_tokens)), Pe(r.prompts || []);
			} catch {}
			if (t && (await Promise.all([
				dt(),
				ft(),
				pt()
			]), n && t)) try {
				let e = await J("/api/enterprise/my-tenants");
				t && ue(e.tenants || []);
			} catch {}
		})(), () => {
			t = !1;
		};
	}, [
		e.initialPrompt,
		n,
		dt,
		ft,
		pt
	]);
	let mt = async (e) => {
		try {
			let t = (await J(`/api/chat/sessions/${encodeURIComponent(e)}`)).session;
			if (!t) return;
			u("chat"), g(e), A(t.messages || []), t.system_prompt && et(t.system_prompt), t.tenant_id !== void 0 && B(t.tenant_id || ""), F(null);
		} catch (e) {
			$(e instanceof Error ? e.message : String(e), "error");
		}
	}, ht = async () => {
		try {
			let e = (await Y("/api/chat/sessions", {
				title: "Cuộc trò chuyện mới",
				system_prompt: $e.trim(),
				tenant_id: z
			})).session?.chat_id || "";
			u("chat"), g(e), A([]), F(null), await dt(), $("Đã tạo cuộc trò chuyện mới!", "ok");
		} catch (e) {
			$(e instanceof Error ? e.message : String(e), "error");
		}
	}, gt = async (e) => {
		try {
			await De(`/api/chat/sessions/${encodeURIComponent(e)}`), h === e && (g(""), A([])), await dt();
		} catch (e) {
			$(e instanceof Error ? e.message : String(e), "error");
		}
	}, _t = async (e) => {
		if (T(e), !e) A([]);
		else try {
			let t = ((await J(`/api/workspaces/messages?session_id=${encodeURIComponent(e)}`)).messages || []).map((e) => ({
				role: e.vai_tro === "user" || e.role === "user" ? "user" : "assistant",
				content: e.noi_dung || e.content || "",
				rating: e.danh_gia || e.rating || "",
				workspace_msg_id: e.id || e.id_tin_nhan
			}));
			A(t), F(null);
		} catch (e) {
			$(e instanceof Error ? e.message : String(e), "error");
		}
	}, vt = async (e) => {
		b(e);
		try {
			let t = (await J(`/api/workspaces/sessions?workspace_id=${encodeURIComponent(e)}`)).sessions || [];
			C(t);
			let n = t[0]?.ma_phien || t[0]?.id || "";
			await _t(n);
		} catch (e) {
			$(e instanceof Error ? e.message : String(e), "error");
		}
	}, yt = async () => {
		let e = E.trim();
		if (e) try {
			await Y("/api/workspaces", { name: e }), D(""), $(`Đã tạo workspace '${e}'`, "ok"), await ft();
		} catch (e) {
			$(e instanceof Error ? e.message : String(e), "error");
		}
	}, bt = async () => {
		try {
			let e = await Y("/api/workspaces/sessions", {
				workspace_id: y || "mac_dinh",
				title: `Phiên ${(/* @__PURE__ */ new Date()).toLocaleTimeString()}`
			}), t = e.ma_phien || e.id || "";
			await vt(y || "mac_dinh"), t && await _t(t), $("Đã tạo phiên Workspace SQLite mới!", "ok");
		} catch (e) {
			$(e instanceof Error ? e.message : String(e), "error");
		}
	}, xt = async () => {
		try {
			let t = await Y("/api/workspaces/export-dpo", { workspace_id: y || null });
			t.duong_dan && ee(t.duong_dan), $("Đã xuất DPO dataset từ Workspace!", "ok"), e.downloadFile && t.duong_dan && e.downloadFile(t.duong_dan);
		} catch (e) {
			$(e instanceof Error ? e.message : String(e), "error");
		}
	}, St = async (e) => {
		let t = Array.from(e);
		if (t.length) {
			V(!0);
			try {
				for (let e of t) {
					let t = new FormData();
					t.append("file", e), t.append("chunk_size", "300");
					let n = await Oe("/api/rag/upload", t);
					$(`📎 Đã nạp '${e.name}' vào .vaidb (${n.chunks ?? 0} chunks${n.ocr_used ? " • OCR" : ""}) & tự bật RAG!`, "ok");
				}
				oe(!0), await pt();
			} catch (e) {
				$(e instanceof Error ? e.message : String(e), "error");
			} finally {
				V(!1), he.current && (he.current.value = "");
			}
		}
	}, Ct = async (e) => {
		let t = Array.from(e).filter((e) => e.type.startsWith("image/"));
		if (!t.length) {
			$("Vui lòng chọn tệp ảnh PNG, JPEG, WEBP hoặc GIF.", "warn");
			return;
		}
		let n = Math.max(0, 4 - W.length);
		if (n <= 0) {
			$("Tối đa 4 ảnh Vision mỗi lượt gửi.", "warn");
			return;
		}
		let r = [];
		for (let e of t.slice(0, n)) {
			if (e.size > 8388608) {
				$(`Ảnh '${e.name}' vượt quá 8 MB.`, "warn");
				continue;
			}
			let t = await new Promise((t, n) => {
				let r = new FileReader();
				r.onload = () => t(String(r.result || "")), r.onerror = () => n(/* @__PURE__ */ Error("Không thể đọc tệp ảnh.")), r.readAsDataURL(e);
			});
			r.push({
				name: e.name,
				mime_type: e.type || "image/png",
				data_url: t,
				size_bytes: e.size
			});
		}
		r.length > 0 && (ye((e) => [...e, ...r].slice(0, 4)), $(`🖼️ Đã đính kèm ${r.length} ảnh Vision!`, "ok")), be.current && (be.current.value = "");
	}, wt = () => {
		if (!xe) return null;
		try {
			let e = JSON.parse(Te);
			return e && typeof e == "object" && !Array.isArray(e) ? e : ($("JSON Schema phải là một JSON object hợp lệ.", "error"), null);
		} catch (e) {
			return $(`JSON Schema lỗi cú pháp: ${e instanceof Error ? e.message : String(e)}`, "error"), null;
		}
	}, Tt = async () => {
		ut(!0);
		try {
			let e = await Y("/api/chat/load", {
				backend: Ve,
				model_path: We.trim() || "micro-core-edge",
				base_url: Ye.trim(),
				api_key: Ze.trim(),
				save_config: !0,
				system_prompt: $e.trim(),
				temperature: qe(tt, .7),
				max_tokens: qe(at, 1024)
			});
			e.loaded && Be(e.loaded), Qe(""), $(e.status || "Đã lưu & kết nối model thành công!", "ok"), q(!1);
		} catch (e) {
			$(e instanceof Error ? e.message : String(e), "error");
		} finally {
			ut(!1);
		}
	}, Et = async (e, t, n) => {
		let r = k[e];
		if (r) try {
			if (l === "workspace" && r.workspace_msg_id) await Y("/api/workspaces/feedback", {
				message_id: r.workspace_msg_id,
				rating: t,
				...n ? { corrected_answer: n } : {}
			});
			else if (h) await Y(`/api/chat/sessions/${encodeURIComponent(h)}/feedback`, {
				message_index: e,
				rating: t,
				...n ? { corrected_answer: n } : {}
			});
			else {
				$("Hãy lưu trong phiên Chat hoặc Workspace để ghi nhận DPO.", "warn");
				return;
			}
			A((n) => n.map((n, r) => r === e ? {
				...n,
				rating: t
			} : n)), F(null), ae(""), $(n ? "✅ Đã lưu cặp sửa (Chosen) vào DPO!" : `Đã ghi nhận đánh giá ${t === "up" ? "👍" : "👎"}!`, "ok");
		} catch (e) {
			$(e instanceof Error ? e.message : String(e), "error");
		}
	}, Dt = async (e) => {
		if (M) return;
		let t = (e ?? te).trim();
		if (!t) return;
		if (j(""), l === "workspace") {
			N(!0);
			try {
				let e = w;
				if (!e) {
					let n = await Y("/api/workspaces/sessions", {
						workspace_id: y || "mac_dinh",
						title: t.slice(0, 36)
					});
					e = n.ma_phien || n.id || "", T(e);
				}
				await Y("/api/workspaces/messages", {
					session_id: e,
					message: t
				}), await vt(y || "mac_dinh"), e && await _t(e);
			} catch (e) {
				$(e instanceof Error ? e.message : String(e), "error");
			} finally {
				N(!1);
			}
			return;
		}
		let r = wt();
		if (xe && !r) return;
		let i = [...W];
		if (ye([]), n && R) {
			N(!0);
			let e = new AbortController();
			P.current = e;
			let n = [], a = "", o = [], s = null, c = [];
			A((e) => [
				...e,
				{
					role: "user",
					content: t,
					images: i.length ? i : void 0
				},
				{
					role: "assistant",
					content: "🔧 Đang khởi chạy vòng lặp Native ReAct MCP..."
				}
			]);
			try {
				await ke("/api/enterprise/agents/tool-chat/stream", {
					message: t,
					tenant_id: z || null,
					max_steps: 4,
					images: i,
					response_schema: r,
					response_schema_name: Ce
				}, (e, t) => {
					if (e === "tool_call") n.push({
						tool: String(t.name || "tool"),
						name: String(t.name || "tool"),
						arguments: t.arguments || {},
						status: "running"
					});
					else if (e === "tool_result") {
						let e = n.findIndex((e) => e.name === String(t.name || "") && e.status === "running");
						e >= 0 ? n[e] = {
							...n[e],
							status: String(t.status || "ok"),
							approval_id: typeof t.approval_id == "string" ? t.approval_id : void 0
						} : n.push({
							tool: String(t.name || "tool"),
							status: String(t.status || "ok"),
							approval_id: typeof t.approval_id == "string" ? t.approval_id : void 0
						});
					} else if (e === "hitl_pending") {
						let e = String(t.approval_id || "");
						e && !o.includes(e) && o.push(e);
					} else if (e === "token") t.delta === void 0 ? t.text !== void 0 && (a = String(t.text)) : a += String(t.delta);
					else if (e === "done") typeof t.answer == "string" && (a = t.answer), Array.isArray(t.pending_approvals) && (o = t.pending_approvals.map(String)), typeof t.structured_valid == "boolean" && (s = t.structured_valid), Array.isArray(t.schema_errors) && (c = t.schema_errors.map(String));
					else if (e === "error") throw Error(String(t.error || "MCP Stream Error"));
					A((e) => {
						let t = [...e];
						return t[t.length - 1] = {
							role: "assistant",
							content: a || "🔧 Đang thực thi công cụ MCP...",
							tool_calls: [...n],
							pending_approvals: [...o],
							structured_valid: s,
							schema_errors: c
						}, t;
					});
				}, e.signal);
			} catch (e) {
				if (!(e instanceof Error && e.name === "AbortError")) {
					let t = e instanceof Error ? e.message : String(e);
					A((e) => {
						let n = [...e];
						return n[n.length - 1] = {
							role: "assistant",
							content: `❌ ${t}`
						}, n;
					}), $(t, "error");
				}
			} finally {
				N(!1), P.current = null;
			}
			return;
		}
		let a = h;
		if (!a) try {
			a = (await Y("/api/chat/sessions", {
				title: t.slice(0, 42),
				system_prompt: $e.trim(),
				tenant_id: z
			})).session?.chat_id || "", g(a);
		} catch {}
		let o = k.slice(-12).map((e) => ({
			role: e.role,
			content: e.content
		}));
		A((e) => [
			...e,
			{
				role: "user",
				content: t,
				images: i.length ? i : void 0
			},
			{
				role: "assistant",
				content: ""
			}
		]), N(!0);
		let s = new AbortController();
		P.current = s;
		let c = performance.now(), u = "", d = [], f = "", p = "", m = null, _ = [], v = null;
		try {
			if (await ke("/api/chat/stream", {
				message: t,
				history: o,
				chat_id: a || void 0,
				tenant_id: z || void 0,
				enable_memgpt: L,
				enable_rag: I,
				show_speed: !r,
				system_prompt: $e.trim(),
				temperature: qe(tt, .7),
				top_p: qe(rt, .9),
				max_tokens: qe(at, 1024),
				repetition_penalty: qe(st, 1.1),
				images: i,
				response_schema: r,
				response_schema_name: Ce
			}, (e, t) => {
				e === "token" ? (t.delta === void 0 ? t.text !== void 0 && (u = String(t.text)) : u += String(t.delta), A((e) => {
					let t = [...e];
					return t.length > 0 && (t[t.length - 1] = {
						...t[t.length - 1],
						content: u
					}), t;
				})) : e === "done" ? (t.text !== void 0 && (u = String(t.text)), Array.isArray(t.citations) && (d = t.citations), typeof t.trace_id == "string" && (f = t.trace_id), typeof t.dlp_action == "string" && (p = t.dlp_action), typeof t.structured_valid == "boolean" && (m = t.structured_valid), Array.isArray(t.schema_errors) && (_ = t.schema_errors.map(String))) : e === "error" && (v = Error(String(t.error || t.detail || "Lỗi suy luận SSE")));
			}, s.signal), v) throw v;
			let e = Math.max(.05, (performance.now() - c) / 1e3), n = `⚡ ${(Math.max(1, Math.round(u.split(/\s+/).filter(Boolean).length * 1.3)) / e).toFixed(1)} tok/s • ${e.toFixed(1)}s`;
			A((e) => {
				let t = [...e];
				return t.length > 0 && (t[t.length - 1] = {
					role: "assistant",
					content: u || "(Trống)",
					citations: d,
					trace_id: f || void 0,
					dlp_action: p || void 0,
					speed_label: n,
					model: ze.model,
					structured_valid: m,
					schema_errors: _
				}), t;
			}), await dt();
		} catch (e) {
			if (e instanceof Error && e.name === "AbortError") A((e) => {
				let t = [...e];
				return t.length > 0 && (t[t.length - 1] = {
					role: "assistant",
					content: u || "(Đã dừng bởi người dùng)",
					speed_label: "⏹ Đã dừng"
				}), t;
			});
			else {
				let t = e instanceof Error ? e.message : String(e);
				A((e) => {
					let n = [...e];
					return n.length > 0 && (n[n.length - 1] = {
						role: "assistant",
						content: `❌ ${t}`
					}), n;
				}), $(t, "error");
			}
		} finally {
			N(!1), P.current = null;
		}
	}, Ot = _e(() => {
		let e = d.trim().toLowerCase();
		return e ? p.filter((t) => t.title.toLowerCase().includes(e)) : p;
	}, [p, d]), kt = Number(de?.total_docs ?? 0), At = Number(de?.total_chunks ?? 0), jt = de?.embedding_status?.mode === "dense";
	return /* @__PURE__ */ Z("div", {
		class: "u-ws-root",
		"data-preact-root": "1",
		children: [
			/* @__PURE__ */ Z("div", {
				class: "subtabs u-ws-top-tabs",
				role: "tablist",
				children: [/* @__PURE__ */ Z("button", {
					type: "button",
					role: "tab",
					"aria-selected": r === "unified-chat" ? "true" : "false",
					"aria-controls": "sub-unified-chat",
					class: `subtab-btn${r === "unified-chat" ? " active" : ""}`,
					"data-sub": "unified-chat",
					onClick: () => i("unified-chat"),
					children: t("ws.tab.workspace")
				}), /* @__PURE__ */ Z("button", {
					type: "button",
					role: "tab",
					"aria-selected": r === "model-runner" ? "true" : "false",
					"aria-controls": "sub-model-runner",
					class: `subtab-btn${r === "model-runner" ? " active" : ""}`,
					"data-sub": "model-runner",
					onClick: () => i("model-runner"),
					children: t("ws.tab.runner")
				})]
			}),
			/* @__PURE__ */ Z("div", {
				class: `subpanel${r === "unified-chat" ? " active" : ""}`,
				id: "sub-unified-chat",
				role: "tabpanel",
				"aria-hidden": r === "unified-chat" ? "false" : "true",
				children: /* @__PURE__ */ Z("div", {
					class: `uw-shell${s ? "" : " rail-collapsed"}`,
					children: [
						/* @__PURE__ */ Z("aside", {
							class: "uw-rail card",
							"aria-label": "Chat history and workspaces",
							children: [/* @__PURE__ */ Z("div", {
								class: "uw-rail-mode",
								role: "group",
								children: [/* @__PURE__ */ Z("button", {
									type: "button",
									class: `uw-mode-pill${l === "chat" ? " active" : ""}`,
									id: "btn-uw-mode-chat",
									onClick: () => {
										u("chat"), F(null);
									},
									children: t("ws.mode.chat")
								}), /* @__PURE__ */ Z("button", {
									type: "button",
									class: `uw-mode-pill${l === "workspace" ? " active" : ""}`,
									id: "btn-uw-mode-ws",
									onClick: () => {
										u("workspace"), ft();
									},
									children: t("ws.mode.dpo")
								})]
							}), l === "chat" ? /* @__PURE__ */ Z(S, { children: [
								/* @__PURE__ */ Z("button", {
									type: "button",
									class: "btn btn-ok btn-sm uw-full-btn",
									id: "btn-uw-new-chat",
									onClick: () => void ht(),
									children: t("ws.new_chat")
								}),
								/* @__PURE__ */ Z("input", {
									type: "search",
									class: "uw-rail-search",
									placeholder: t("ws.search_sessions"),
									value: d,
									onInput: (e) => f(e.currentTarget.value)
								}),
								/* @__PURE__ */ Z("div", {
									class: "uw-sess-list",
									children: Ot.length === 0 ? /* @__PURE__ */ Z("div", {
										class: "subtitle uw-empty-rail",
										children: t("ws.empty_sessions")
									}) : Ot.map((e) => /* @__PURE__ */ Z("div", {
										class: `chat-sess-item${e.chat_id === h ? " active" : ""}`,
										onClick: () => void mt(e.chat_id),
										children: [/* @__PURE__ */ Z("div", {
											class: "chat-sess-title",
											title: e.title,
											children: e.title
										}), /* @__PURE__ */ Z("div", {
											class: "uw-sess-meta",
											children: [/* @__PURE__ */ Z("span", {
												class: "subtitle",
												children: e.message_count ?? 0
											}), /* @__PURE__ */ Z("button", {
												type: "button",
												class: "btn-del-chat-sess",
												title: "Xóa",
												onClick: (t) => {
													t.stopPropagation(), gt(e.chat_id);
												},
												children: "✕"
											})]
										})]
									}, e.chat_id))
								})
							] }) : /* @__PURE__ */ Z("div", {
								class: "uw-ws-pane",
								children: [
									/* @__PURE__ */ Z("div", {
										class: "uw-ws-create",
										children: [/* @__PURE__ */ Z("input", {
											type: "text",
											placeholder: t("ws.new_ws_placeholder"),
											value: E,
											onInput: (e) => D(e.currentTarget.value)
										}), /* @__PURE__ */ Z("button", {
											type: "button",
											class: "btn btn-ok btn-sm",
											onClick: () => void yt(),
											children: "➕"
										})]
									}),
									/* @__PURE__ */ Z("label", {
										for: "uw-ws-select",
										children: "Workspace (SQLite)"
									}),
									/* @__PURE__ */ Z("select", {
										id: "uw-ws-select",
										value: y,
										onChange: (e) => void vt(e.currentTarget.value),
										children: _.map((e) => {
											let t = e.ma_workspace || e.id || "mac_dinh";
											return /* @__PURE__ */ Z("option", {
												value: t,
												children: e.ten || e.name || t
											}, t);
										})
									}),
									/* @__PURE__ */ Z("div", {
										class: "uw-ws-btns",
										children: [/* @__PURE__ */ Z("button", {
											type: "button",
											class: "btn btn-ok btn-sm",
											onClick: () => void bt(),
											children: t("ws.new_session")
										}), /* @__PURE__ */ Z("button", {
											type: "button",
											class: "btn btn-outline btn-sm",
											onClick: () => void xt(),
											children: t("ws.export_dpo")
										})]
									}),
									/* @__PURE__ */ Z("div", {
										class: "uw-sess-list",
										children: x.length === 0 ? /* @__PURE__ */ Z("div", {
											class: "subtitle uw-empty-rail",
											children: t("ws.empty_sessions")
										}) : x.map((e) => {
											let t = e.ma_phien || e.id || "";
											return /* @__PURE__ */ Z("div", {
												class: `chat-sess-item${t === w ? " active" : ""}`,
												onClick: () => void _t(t),
												children: /* @__PURE__ */ Z("div", {
													class: "chat-sess-title",
													children: e.tieu_de || e.title || t
												})
											}, t);
										})
									}),
									e.downloadFile && /* @__PURE__ */ Z("button", {
										type: "button",
										class: "btn btn-outline btn-sm uw-full-btn",
										onClick: () => e.downloadFile && void e.downloadFile(O),
										children: "⬇️ Tải DPO (.jsonl)"
									})
								]
							})]
						}),
						/* @__PURE__ */ Z("section", {
							class: `uw-stage card${H ? " is-dragging" : ""}`,
							onDragOver: (e) => {
								e.preventDefault(), me(!0);
							},
							onDragLeave: () => me(!1),
							onDrop: (e) => {
								e.preventDefault(), me(!1), e.dataTransfer?.files?.length && St(e.dataTransfer.files);
							},
							children: [
								H && /* @__PURE__ */ Z("div", {
									class: "uw-drop-overlay",
									children: /* @__PURE__ */ Z("div", {
										class: "uw-drop-box",
										children: t("ws.drop_hint")
									})
								}),
								/* @__PURE__ */ Z("header", {
									class: "uw-header",
									children: [/* @__PURE__ */ Z("div", {
										class: "uw-header-left",
										children: [
											/* @__PURE__ */ Z("button", {
												type: "button",
												class: "btn btn-sm btn-outline",
												title: "Toggle history rail",
												onClick: () => c((e) => !e),
												children: "☰"
											}),
											/* @__PURE__ */ Z("button", {
												type: "button",
												class: "uw-model-pill",
												id: "btn-uw-model-pill",
												onClick: () => q(!0),
												children: [
													/* @__PURE__ */ Z("span", {
														class: "uw-dot-ok",
														"aria-hidden": "true"
													}),
													/* @__PURE__ */ Z("strong", { children: ze.model || "micro-core-edge" }),
													/* @__PURE__ */ Z("span", {
														class: "uw-pill-sub",
														children: [
															"(",
															ze.backend || "edge",
															")"
														]
													}),
													ze.lora_path && /* @__PURE__ */ Z(Q, {
														tone: "accent",
														compact: !0,
														children: "🧩 LoRA"
													})
												]
											}),
											At > 0 && /* @__PURE__ */ Z(Q, {
												tone: jt ? "ok" : "info",
												compact: !0,
												children: [
													"📚 ",
													kt,
													" docs • ",
													At,
													" chunks"
												]
											})
										]
									}), /* @__PURE__ */ Z("div", {
										class: "uw-header-right",
										children: [
											/* @__PURE__ */ Z("div", {
												class: "uw-popover-wrap",
												children: [/* @__PURE__ */ Z("button", {
													type: "button",
													class: "btn btn-sm btn-outline",
													id: "btn-uw-prompts",
													onClick: () => Me((e) => !e),
													children: t("ws.prompt_lib")
												}), X && /* @__PURE__ */ Z("div", {
													class: "uw-popover card",
													children: [/* @__PURE__ */ Z("div", {
														class: "u-card-head",
														children: [/* @__PURE__ */ Z("strong", { children: "📚 Thư viện Prompt Phòng ban" }), /* @__PURE__ */ Z("button", {
															type: "button",
															class: "btn btn-sm btn-outline",
															onClick: () => Me(!1),
															children: "✕"
														})]
													}), Ne.length === 0 ? /* @__PURE__ */ Z("div", {
														class: "subtitle",
														children: "Chưa có mẫu Prompt. Tạo tại mục Agents & DAG → Thư viện Prompt."
													}) : /* @__PURE__ */ Z("div", {
														class: "uw-prompt-list",
														children: Ne.slice(0, 8).map((e) => /* @__PURE__ */ Z("button", {
															type: "button",
															class: "uw-prompt-item",
															onClick: () => {
																e.system_prompt && et(e.system_prompt), e.starter_message && j(e.starter_message), Me(!1), $(`Đã nạp Prompt '${e.title}'!`, "ok");
															},
															children: [/* @__PURE__ */ Z("strong", { children: e.title }), /* @__PURE__ */ Z("span", {
																class: "subtitle",
																children: e.department || "Chung"
															})]
														}, e.id))
													})]
												})]
											}),
											/* @__PURE__ */ Z("button", {
												type: "button",
												class: "btn btn-sm btn-outline",
												id: "btn-uw-settings",
												onClick: () => q((e) => !e),
												children: t("ws.model_settings")
											}),
											/* @__PURE__ */ Z("button", {
												type: "button",
												class: "btn btn-sm btn-outline",
												id: "btn-uw-clear",
												onClick: () => {
													A([]), g(""), F(null);
												},
												children: t("ws.clear")
											})
										]
									})]
								}),
								/* @__PURE__ */ Z("div", {
									class: "chat-box uw-feed",
									id: "uw-chat-box",
									"data-no-i18n": "1",
									children: [k.length === 0 ? /* @__PURE__ */ Z("div", {
										class: "uw-welcome",
										children: [
											/* @__PURE__ */ Z("div", {
												class: "uw-welcome-badge",
												children: "✨ EvoNet-Studio v3.0"
											}),
											/* @__PURE__ */ Z("h3", { children: t("ws.welcome_title") }),
											/* @__PURE__ */ Z("p", {
												class: "subtitle",
												children: t("ws.welcome_sub")
											}),
											/* @__PURE__ */ Z("div", {
												class: "uw-starters",
												children: [
													/* @__PURE__ */ Z("button", {
														type: "button",
														class: "uw-starter-card",
														onClick: () => {
															oe(!0), Dt("Tóm tắt những điểm quan trọng nhất trong kho tài liệu .vaidb hiện tại và kèm trích dẫn nguồn.");
														},
														children: [/* @__PURE__ */ Z("strong", { children: "📚 Hỏi đáp Tài liệu .vaidb" }), /* @__PURE__ */ Z("span", { children: "Tìm kiếm lai ONNX + FTS5 kèm trích dẫn [1]" })]
													}),
													/* @__PURE__ */ Z("button", {
														type: "button",
														class: "uw-starter-card",
														onClick: () => void Dt("So sánh ưu nhược điểm giữa QLoRA, DoRA và Full Fine-Tuning cho mô hình tiếng Việt 7B."),
														children: [/* @__PURE__ */ Z("strong", { children: "🚀 Kiến trúc Fine-Tuning" }), /* @__PURE__ */ Z("span", { children: "So sánh QLoRA, DoRA, GRPO & VRAM" })]
													}),
													/* @__PURE__ */ Z("button", {
														type: "button",
														class: "uw-starter-card",
														onClick: () => void Dt("Đề xuất checklist bảo vệ dữ liệu cá nhân theo Nghị định 13/2023/NĐ-CP khi triển khai AI nội bộ."),
														children: [/* @__PURE__ */ Z("strong", { children: "🛡️ Tuân thủ NĐ13 / DLP" }), /* @__PURE__ */ Z("span", { children: "Thiết kế AI Privacy Gateway nội bộ" })]
													}),
													/* @__PURE__ */ Z("button", {
														type: "button",
														class: "uw-starter-card",
														onClick: () => {
															i("model-runner");
														},
														children: [/* @__PURE__ */ Z("strong", { children: "⚡ Chọn Model HF / LoRA / Ollama" }), /* @__PURE__ */ Z("span", { children: "Mở danh mục Qwen3, Gemma 3, Llama 4 & LoRA" })]
													})
												]
											})
										]
									}) : k.map((e, n) => e.role === "user" ? /* @__PURE__ */ Z("div", {
										class: "msg msg-user uw-msg-user",
										children: [e.images && e.images.length > 0 && /* @__PURE__ */ Z("div", {
											class: "uw-vision-msg-thumbs",
											children: e.images.map((e, t) => /* @__PURE__ */ Z("img", {
												src: e.data_url,
												alt: e.name,
												class: "uw-vision-msg-img"
											}, t))
										}), /* @__PURE__ */ Z("div", { children: e.content })]
									}, n) : /* @__PURE__ */ Z("div", {
										class: "msg msg-bot uw-msg-bot",
										children: [
											e.content ? /* @__PURE__ */ Z(Le, {
												text: e.content,
												thinkingLabel: t("rag.thinking")
											}) : /* @__PURE__ */ Z("div", {
												class: "subtitle",
												children: "⏳ Đang suy luận..."
											}),
											e.tool_calls && e.tool_calls.length > 0 && /* @__PURE__ */ Z("div", {
												class: "u-badge-row u-mt-sm",
												children: e.tool_calls.map((e, t) => /* @__PURE__ */ Z(Q, {
													tone: e.status === "approval_required" ? "warn" : "info",
													compact: !0,
													children: [
														"🔧 ",
														e.tool,
														" (",
														e.status || "ok",
														")"
													]
												}, t))
											}),
											e.pending_approvals && e.pending_approvals.length > 0 && /* @__PURE__ */ Z("div", {
												class: "uw-hitl-alert",
												children: [/* @__PURE__ */ Z("span", { children: ["⏸️ Chờ phê duyệt HITL: ", e.pending_approvals.join(", ")] }), /* @__PURE__ */ Z("button", {
													type: "button",
													class: "btn btn-sm btn-ok",
													onClick: () => {
														window.evoApp?.navigate && window.evoApp.navigate("enterprise", "ent-ops");
													},
													children: "🔐 Mở Hàng đợi Phê duyệt HITL"
												})]
											}),
											/* @__PURE__ */ Z(Re, {
												citations: e.citations,
												headerLabel: t("rag.citations_header")
											}),
											/* @__PURE__ */ Z("div", {
												class: "msg-actions uw-msg-actions",
												children: [
													/* @__PURE__ */ Z("button", {
														type: "button",
														class: "btn btn-sm btn-outline",
														onClick: () => void je(e.content, "Phản hồi AI"),
														children: t("ws.copy")
													}),
													/* @__PURE__ */ Z("button", {
														type: "button",
														class: `btn btn-sm btn-outline btn-ch-rate${e.rating === "up" ? " is-rated-ok" : ""}`,
														onClick: () => void Et(n, "up"),
														children: t("ws.rate_up")
													}),
													/* @__PURE__ */ Z("button", {
														type: "button",
														class: `btn btn-sm btn-outline btn-ch-rate${e.rating === "down" ? " is-rated-bad" : ""}`,
														onClick: () => {
															F(re === n ? null : n), ae("");
														},
														children: t("ws.rate_down")
													}),
													e.structured_valid === !0 && /* @__PURE__ */ Z(Q, {
														tone: "ok",
														compact: !0,
														children: "✅ JSON Schema Valid"
													}),
													e.structured_valid === !1 && /* @__PURE__ */ Z(Q, {
														tone: "warn",
														compact: !0,
														children: [
															"⚠️ Schema (",
															(e.schema_errors || []).length,
															" lỗi)"
														]
													}),
													e.dlp_action && e.dlp_action !== "allow" && /* @__PURE__ */ Z(Q, {
														tone: "warn",
														compact: !0,
														children: ["🛡️ DLP: ", e.dlp_action.toUpperCase()]
													}),
													e.trace_id && /* @__PURE__ */ Z(Q, {
														tone: "info",
														compact: !0,
														children: ["🔎 ", e.trace_id.slice(0, 12)]
													}),
													e.speed_label && /* @__PURE__ */ Z("span", {
														class: "subtitle uw-speed-meta",
														children: e.speed_label
													})
												]
											}),
											re === n && /* @__PURE__ */ Z("div", {
												class: "uw-dpo-box",
												children: [/* @__PURE__ */ Z("textarea", {
													rows: 2,
													placeholder: "Nhập câu trả lời chuẩn (Chosen) để nạp cặp DPO vào Flywheel...",
													value: ie,
													onInput: (e) => ae(e.currentTarget.value)
												}), /* @__PURE__ */ Z("div", {
													class: "btn-row",
													children: [/* @__PURE__ */ Z("button", {
														type: "button",
														class: "btn btn-sm btn-ok",
														onClick: () => {
															ie.trim() ? Et(n, "down", ie.trim()) : $("Nhập câu trả lời chuẩn trước khi lưu DPO!", "warn");
														},
														children: t("ws.save_dpo")
													}), /* @__PURE__ */ Z("button", {
														type: "button",
														class: "btn btn-sm btn-outline",
														onClick: () => F(null),
														children: "✕"
													})]
												})]
											})
										]
									}, n)), /* @__PURE__ */ Z("div", { ref: ne })]
								}),
								/* @__PURE__ */ Z("div", {
									class: "uw-composer",
									children: [
										/* @__PURE__ */ Z("div", {
											class: "uw-composer-bar",
											children: [
												/* @__PURE__ */ Z("input", {
													ref: he,
													type: "file",
													class: "u-sr-file",
													multiple: !0,
													accept: ".pdf,.docx,.xlsx,.pptx,.csv,.tsv,.txt,.md,.json,.jsonl,.png,.jpg,.jpeg,.webp",
													onChange: (e) => {
														let t = e.currentTarget.files;
														t && t.length && St(t);
													}
												}),
												/* @__PURE__ */ Z("button", {
													type: "button",
													class: "uw-tool-pill",
													id: "btn-uw-attach",
													disabled: pe,
													onClick: () => he.current?.click(),
													children: pe ? "⏳ Uploading..." : t("ws.attach_doc")
												}),
												/* @__PURE__ */ Z("input", {
													ref: be,
													type: "file",
													class: "u-sr-file",
													multiple: !0,
													accept: "image/png,image/jpeg,image/webp,image/gif",
													onChange: (e) => {
														let t = e.currentTarget.files;
														t && t.length && Ct(t);
													}
												}),
												/* @__PURE__ */ Z("button", {
													type: "button",
													class: `uw-tool-pill${W.length > 0 ? " active" : ""}`,
													id: "btn-uw-vision",
													onClick: () => be.current?.click(),
													children: [t("ws.attach_vision"), W.length > 0 && /* @__PURE__ */ Z("span", {
														class: "uw-pill-count",
														children: W.length
													})]
												}),
												/* @__PURE__ */ Z("button", {
													type: "button",
													class: `uw-tool-pill${xe ? " active" : ""}`,
													id: "uw-toggle-schema",
													"aria-pressed": xe ? "true" : "false",
													onClick: () => Se((e) => !e),
													children: t("ws.schema_toggle")
												}),
												/* @__PURE__ */ Z("button", {
													type: "button",
													class: `uw-tool-pill${I ? " active" : ""}`,
													id: "uw-toggle-rag",
													"aria-pressed": I ? "true" : "false",
													onClick: () => oe((e) => !e),
													children: [t("ws.rag_toggle"), At > 0 && /* @__PURE__ */ Z("span", {
														class: "uw-pill-count",
														children: At
													})]
												}),
												/* @__PURE__ */ Z("button", {
													type: "button",
													class: `uw-tool-pill${L ? " active" : ""}`,
													id: "uw-toggle-memgpt",
													"aria-pressed": L ? "true" : "false",
													onClick: () => se((e) => !e),
													children: t("ws.memgpt_toggle")
												}),
												n && /* @__PURE__ */ Z("button", {
													type: "button",
													class: `uw-tool-pill${R ? " active" : ""}`,
													id: "uw-toggle-mcp",
													"aria-pressed": R ? "true" : "false",
													onClick: () => ce((e) => !e),
													children: t("ws.mcp_toggle")
												}),
												n && le.length > 0 && /* @__PURE__ */ Z("select", {
													class: "uw-tenant-select",
													"aria-label": "Tenant RAG",
													value: z,
													onChange: (e) => {
														let t = e.currentTarget.value;
														t !== z && k.length > 0 && (A([]), g(""), $("Đã chuyển Tenant RAG — tự động mở luồng trò chuyện mới để tránh rò rỉ ngữ cảnh liên Tenant.", "info")), B(t);
													},
													children: [/* @__PURE__ */ Z("option", {
														value: "",
														children: "🏢 Global RAG"
													}), le.map((e) => /* @__PURE__ */ Z("option", {
														value: e.tenant_id,
														children: ["🏢 ", e.name || e.tenant_id]
													}, e.tenant_id))]
												})
											]
										}),
										W.length > 0 && /* @__PURE__ */ Z("div", {
											class: "uw-vision-strip",
											id: "uw-vision-strip",
											children: W.map((e, t) => /* @__PURE__ */ Z("div", {
												class: "uw-vision-chip",
												children: [
													/* @__PURE__ */ Z("img", {
														src: e.data_url,
														alt: e.name,
														class: "uw-vision-thumb"
													}),
													/* @__PURE__ */ Z("span", { children: e.name }),
													/* @__PURE__ */ Z("button", {
														type: "button",
														class: "btn-del-chat-sess",
														onClick: () => ye((e) => e.filter((e, n) => n !== t)),
														children: "✕"
													})
												]
											}, t))
										}),
										xe && /* @__PURE__ */ Z("div", {
											class: "uw-schema-panel",
											id: "uw-schema-panel",
											children: [/* @__PURE__ */ Z("div", {
												class: "uw-schema-head",
												children: [/* @__PURE__ */ Z("strong", { children: [
													"📐 Structured Output JSON Schema (",
													Ce,
													")"
												] }), /* @__PURE__ */ Z("div", {
													class: "uw-schema-presets",
													children: Object.entries(Ge).map(([e, t]) => /* @__PURE__ */ Z("button", {
														type: "button",
														class: "pg-chip",
														onClick: () => {
															we(t.name), K(t.schema);
														},
														children: t.label
													}, e))
												})]
											}), /* @__PURE__ */ Z("textarea", {
												id: "uw-schema-input",
												class: "uw-schema-textarea",
												rows: 4,
												value: Te,
												onInput: (e) => K(e.currentTarget.value)
											})]
										}),
										/* @__PURE__ */ Z("div", {
											class: "uw-input-row",
											children: [/* @__PURE__ */ Z("textarea", {
												id: "uw-input",
												rows: 2,
												placeholder: t("ws.composer_placeholder"),
												value: te,
												onInput: (e) => j(e.currentTarget.value),
												onPaste: (e) => {
													let t = e.clipboardData?.items;
													if (!t) return;
													let n = [];
													for (let e = 0; e < t.length; e += 1) if (t[e].type.startsWith("image/")) {
														let r = t[e].getAsFile();
														r && n.push(r);
													}
													n.length > 0 && (e.preventDefault(), Ct(n));
												},
												onKeyDown: (e) => {
													e.key === "Enter" && !e.shiftKey && (e.preventDefault(), Dt());
												}
											}), M ? /* @__PURE__ */ Z("button", {
												type: "button",
												class: "btn btn-danger uw-send-btn",
												id: "btn-uw-stop",
												onClick: () => P.current?.abort(),
												children: t("ws.stop")
											}) : /* @__PURE__ */ Z("button", {
												type: "button",
												class: "btn btn-ok uw-send-btn",
												id: "btn-uw-send",
												onClick: () => void Dt(),
												children: t("ws.send")
											})]
										})
									]
								})
							]
						}),
						Ee && /* @__PURE__ */ Z("div", {
							class: "uw-drawer-backdrop",
							onClick: () => q(!1),
							children: /* @__PURE__ */ Z("aside", {
								class: "uw-drawer card",
								role: "dialog",
								"aria-modal": "true",
								"aria-label": t("ws.drawer_title"),
								onClick: (e) => e.stopPropagation(),
								children: [
									/* @__PURE__ */ Z("div", {
										class: "u-card-head",
										children: [/* @__PURE__ */ Z("h3", { children: t("ws.drawer_title") }), /* @__PURE__ */ Z("button", {
											type: "button",
											class: "btn btn-sm btn-outline",
											onClick: () => q(!1),
											children: "✕"
										})]
									}),
									/* @__PURE__ */ Z("div", {
										class: "pg-filter-chips u-mb-md",
										children: Object.entries(Ke).map(([e, t]) => /* @__PURE__ */ Z("button", {
											type: "button",
											class: `pg-chip${Fe === e ? " active" : ""}`,
											onClick: () => {
												Ie(e), et(t.prompt), t.enableRag && oe(!0);
											},
											children: t.label
										}, e))
									}),
									/* @__PURE__ */ Z("div", {
										class: "field",
										children: [/* @__PURE__ */ Z("label", {
											for: "uw-backend",
											children: "Backend"
										}), /* @__PURE__ */ Z("select", {
											id: "uw-backend",
											value: Ve,
											onChange: (e) => He(e.currentTarget.value),
											children: [
												/* @__PURE__ */ Z("option", {
													value: "edge",
													children: "vietnamese-ai Edge Zero-GPU"
												}),
												/* @__PURE__ */ Z("option", {
													value: "ollama",
													children: "Local Ollama (Stream)"
												}),
												/* @__PURE__ */ Z("option", {
													value: "vllm",
													children: "Local vLLM (OpenAI Stream)"
												}),
												/* @__PURE__ */ Z("option", {
													value: "gemini",
													children: "Google Gemini (Stream)"
												}),
												/* @__PURE__ */ Z("option", {
													value: "openai",
													children: "OpenAI (Stream)"
												}),
												/* @__PURE__ */ Z("option", {
													value: "transformers",
													children: "HuggingFace Transformers + LoRA"
												})
											]
										})]
									}),
									/* @__PURE__ */ Z("div", {
										class: "field",
										children: [/* @__PURE__ */ Z("label", {
											for: "uw-model",
											children: "Model Path / ID"
										}), /* @__PURE__ */ Z("input", {
											type: "text",
											id: "uw-model",
											value: We,
											onInput: (e) => Je(e.currentTarget.value)
										})]
									}),
									/* @__PURE__ */ Z("div", {
										class: "form-row",
										children: [/* @__PURE__ */ Z("div", { children: [/* @__PURE__ */ Z("label", {
											for: "uw-baseurl",
											children: "Base URL (tùy chọn)"
										}), /* @__PURE__ */ Z("input", {
											type: "text",
											id: "uw-baseurl",
											placeholder: "http://127.0.0.1:11434",
											value: Ye,
											onInput: (e) => Xe(e.currentTarget.value)
										})] }), /* @__PURE__ */ Z("div", { children: [/* @__PURE__ */ Z("label", {
											for: "uw-apikey",
											children: "API Key (lưu an toàn)"
										}), /* @__PURE__ */ Z("input", {
											type: "password",
											id: "uw-apikey",
											placeholder: "Để trống nếu đã lưu...",
											value: Ze,
											onInput: (e) => Qe(e.currentTarget.value)
										})] })]
									}),
									/* @__PURE__ */ Z("div", {
										class: "field",
										children: [/* @__PURE__ */ Z("label", {
											for: "uw-sysprompt",
											children: "System Prompt"
										}), /* @__PURE__ */ Z("textarea", {
											id: "uw-sysprompt",
											rows: 3,
											value: $e,
											onInput: (e) => et(e.currentTarget.value)
										})]
									}),
									/* @__PURE__ */ Z("div", {
										class: "form-row",
										children: [
											/* @__PURE__ */ Z("div", { children: [/* @__PURE__ */ Z("label", {
												for: "uw-temp",
												children: "Temperature"
											}), /* @__PURE__ */ Z("input", {
												type: "number",
												id: "uw-temp",
												min: 0,
												max: 2,
												step: .1,
												value: tt,
												onInput: (e) => nt(e.currentTarget.value)
											})] }),
											/* @__PURE__ */ Z("div", { children: [/* @__PURE__ */ Z("label", {
												for: "uw-topp",
												children: "Top-P"
											}), /* @__PURE__ */ Z("input", {
												type: "number",
												id: "uw-topp",
												min: .05,
												max: 1,
												step: .05,
												value: rt,
												onInput: (e) => it(e.currentTarget.value)
											})] }),
											/* @__PURE__ */ Z("div", { children: [/* @__PURE__ */ Z("label", {
												for: "uw-maxtok",
												children: "Max Tokens"
											}), /* @__PURE__ */ Z("input", {
												type: "number",
												id: "uw-maxtok",
												min: 32,
												max: 8192,
												step: 64,
												value: at,
												onInput: (e) => ot(e.currentTarget.value)
											})] }),
											/* @__PURE__ */ Z("div", { children: [/* @__PURE__ */ Z("label", {
												for: "uw-rep",
												children: "Rep. Penalty"
											}), /* @__PURE__ */ Z("input", {
												type: "number",
												id: "uw-rep",
												min: 1,
												max: 2,
												step: .05,
												value: st,
												onInput: (e) => ct(e.currentTarget.value)
											})] })
										]
									}),
									/* @__PURE__ */ Z("div", {
										class: "btn-row",
										children: [/* @__PURE__ */ Z("button", {
											type: "button",
											class: "btn btn-ok",
											id: "btn-uw-connect",
											disabled: lt,
											onClick: () => void Tt(),
											children: lt ? "⏳..." : t("ws.connect_save")
										}), /* @__PURE__ */ Z("button", {
											type: "button",
											class: "btn btn-outline",
											onClick: () => {
												q(!1), i("model-runner");
											},
											children: "⚡ HF Catalog & LoRA Lab"
										})]
									})
								]
							})
						})
					]
				})
			}),
			/* @__PURE__ */ Z("div", {
				class: `subpanel${r === "model-runner" ? " active" : ""}`,
				id: "sub-model-runner",
				role: "tabpanel",
				"aria-hidden": r === "model-runner" ? "false" : "true",
				children: /* @__PURE__ */ Z("div", {
					ref: a,
					id: "uw-model-runner-host"
				})
			})
		]
	});
}
// src/main.tsx
var Ye = null, Xe = {};
function Ze() {
	if (Ye) {
		try {
			L(null, Ye);
		} catch {}
		Ye = null;
	}
}
function Qe(e) {
	Xe = {
		...Xe,
		...e
	};
}
function $e(e, t = {}) {
	Ze();
	let n = {
		...t,
		initialEnableRag: t.initialEnableRag ?? Xe.enableRag ?? !1,
		initialPrompt: t.initialPrompt ?? Xe.prompt ?? null
	};
	Xe = {}, e.innerHTML = "", L(/* @__PURE__ */ Z(Je, { bridge: n }), e), Ye = e;
}
function et(e, t = {}) {
	Ze(), e.innerHTML = "", L(/* @__PURE__ */ Z(We, { bridge: t }), e), Ye = e;
}
var tt = {
	mountUnifiedWorkspace: $e,
	mountRagStudio: et,
	unmountActiveView: Ze,
	setPendingWorkspaceIntent: Qe,
	version: "3.0.0"
};
typeof window < "u" && (window.evoUI = tt);
export { tt as default, et as mountRagStudio, $e as mountUnifiedWorkspace, Qe as setPendingWorkspaceIntent, Ze as unmountActiveView };

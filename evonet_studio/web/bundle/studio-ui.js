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
		o.__v = n.__v + 1, t.vnode && t.vnode(o), F(e.__P, o, n, e.__n, e.__P.namespaceURI, 32 & n.__u ? [r] : null, i, r ?? w(n), !!(32 & n.__u), a), o.__v = n.__v, o.__.__k[o.__i] = o, ne(i, o, a), n.__e = n.__ = null, o.__e != r && E(o);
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
	for (c = k(n, t, y, c, b), d = 0; d < b; d++) (p = n.__k[d]) != null && (f = p.__i != -1 && y[p.__i] || m, p.__i = d, v = F(e, p, f, i, a, o, s, c, l, u), g = p.__e, p.ref && f.ref != p.ref && (f.ref && ae(f.ref, null, p), u.push(p.ref, p.__c || g, p)), _ == null && g != null && (_ = g), 4 & p.__u ? (c = A(p, c, e), f.__e && (f.__e = null)) : typeof p.type == "function" && v !== void 0 ? c = v : g && (c = g.nextSibling), p.__u &= -7);
	return n.__e = _, c;
}
function k(e, t, n, r, i) {
	var a, o, s, c, l, u = n.length, d = u, f = 0;
	for (e.__k = Array(i), a = 0; a < i; a++) (o = t[a]) != null && typeof o != "boolean" && typeof o != "function" ? (typeof o == "string" || typeof o == "number" || typeof o == "bigint" || o.constructor == String ? o = e.__k[a] = x(null, o, null, null, null) : _(o) ? o = e.__k[a] = x(S, { children: o }, null, null, null) : o.constructor === void 0 && o.__b > 0 ? o = e.__k[a] = x(o.type, o.props, o.key, o.ref ? o.ref : null, o.__v) : e.__k[a] = o, c = a + f, o.__ = e, o.__b = e.__b + 1, s = null, (l = o.__i = j(o, n, c, d)) != -1 && (d--, (s = n[l]) && (s.__u |= 2)), s == null || s.__v == null ? (l == -1 && (i > u ? f-- : i < u && f++), typeof o.type != "function" && (o.__u |= 4)) : l != c && (l == c - 1 ? f-- : l == c + 1 ? f++ : (l > c ? f-- : f++, o.__u |= 4))) : e.__k[a] = null;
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
function j(e, t, n, r) {
	var i, a, o, s = e.key, c = e.type, l = t[n], u = l != null && !(2 & l.__u);
	if (l === null && s == null || u && s == l.key && c == l.type) return n;
	if (r > +!!u) {
		for (i = n - 1, a = n + 1; i >= 0 || a < t.length;) if ((l = t[o = i >= 0 ? i-- : a++]) != null && !(2 & l.__u) && s == l.key && c == l.type) return o;
	}
	return -1;
}
function M(e, t, n) {
	t[0] == "-" ? e.setProperty(t, n ?? "") : e[t] = n == null ? "" : typeof n != "number" || g.test(t) ? n : n + "px";
}
function N(e, t, n, r, i) {
	var a, o;
	e: if (t == "style") {
		if (typeof n == "string") e.style.cssText = n;
		else {
			if (typeof r == "string" && (e.style.cssText = r = ""), r) for (t in r) n && t in n || M(e.style, t, "");
			if (n) for (t in n) r && n[t] == r[t] || M(e.style, t, n[t]);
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
function P(e) {
	return function(n) {
		if (this.l) {
			var r = this.l[n.type + e];
			if (n[c] == null) n[c] = d++;
			else if (n[c] < r[l]) return;
			return r(t.event ? t.event(n) : n);
		}
	};
}
function F(e, n, r, i, a, o, s, c, l, u) {
	var d, f, p, m, g, b, x, T, E, D, O, k, A, j, M, N, P = n.type;
	if (n.constructor !== void 0) return null;
	128 & r.__u && (l = !!(32 & r.__u), o = [c = n.__e = r.__e]), (d = t.__b) && d(n);
	e: if (typeof P == "function") {
		f = s.length;
		try {
			if (E = n.props, D = P.prototype && P.prototype.render, O = (d = P.contextType) && i[d.__c], k = d ? O ? O.props.value : d.__ : i, r.__c ? T = (p = n.__c = r.__c).__ = p.__E : (D ? n.__c = p = new P(E, k) : (n.__c = p = new C(E, k), p.constructor = P, p.render = oe), O && O.sub(p), p.state || (p.state = {}), p.__n = i, m = p.__d = !0, p.__h = [], p._sb = []), D && p.__s == null && (p.__s = p.state), D && P.getDerivedStateFromProps != null && (p.__s == p.state && (p.__s = v({}, p.__s)), v(p.__s, P.getDerivedStateFromProps(E, p.__s))), g = p.props, b = p.state, p.__v = n, m) D && P.getDerivedStateFromProps == null && p.componentWillMount != null && p.componentWillMount(), D && p.componentDidMount != null && p.__h.push(p.componentDidMount);
			else {
				if (D && P.getDerivedStateFromProps == null && E !== g && p.componentWillReceiveProps != null && p.componentWillReceiveProps(E, k), n.__v == r.__v || !p.__e && p.shouldComponentUpdate != null && !1 === p.shouldComponentUpdate(E, p.__s, k)) {
					n.__v != r.__v && (p.props = E, p.state = p.__s, p.__d = !1), n.__e = r.__e, n.__k = r.__k, n.__k.some(function(e) {
						e && (e.__ = n);
					}), h.push.apply(p.__h, p._sb), p._sb = [], p.__h.length && s.push(p), c = w(r);
					break e;
				}
				p.componentWillUpdate != null && p.componentWillUpdate(E, p.__s, k), D && p.componentDidUpdate != null && p.__h.push(function() {
					p.componentDidUpdate(g, b, x);
				});
			}
			if (p.context = k, p.props = E, p.__P = e, p.__e = !1, A = t.__r, j = 0, D) p.state = p.__s, p.__d = !1, A && A(n), d = p.render(p.props, p.state, p.context), h.push.apply(p.__h, p._sb), p._sb = [];
			else do
				p.__d = !1, A && A(n), d = p.render(p.props, p.state, p.context), p.state = p.__s;
			while (p.__d && ++j < 25);
			p.state = p.__s, p.getChildContext != null && (i = v(v({}, i), p.getChildContext())), D && !m && p.getSnapshotBeforeUpdate != null && (x = p.getSnapshotBeforeUpdate(g, b)), M = d != null && d.type === S && d.key == null ? re(d.props.children) : d, c = ee(e, _(M) ? M : [M], n, r, i, a, o, s, c, l, u), p.base = n.__e, n.__u &= -161, p.__h.length && s.push(p), T && (p.__E = p.__ = null);
		} catch (e) {
			if (s.length = f, n.__v = null, l || o != null) {
				if (e.then) {
					for (n.__u |= l ? 160 : 128; c && c.nodeType == 8 && c.nextSibling;) c = c.nextSibling;
					o != null && (o[o.indexOf(c)] = null), n.__e = c;
				} else if (o != null) for (N = o.length; N--;) y(o[N]);
			} else n.__e = r.__e;
			n.__k ?? (n.__k = r.__k || []), e.then || te(n), t.__e(e, n, r);
		}
	} else o == null && n.__v == r.__v ? (n.__k = r.__k, n.__e = r.__e) : c = n.__e = ie(r.__e, n, r, i, a, o, s, l, u);
	return (d = t.diffed) && d(n), 128 & n.__u ? void 0 : c;
}
function te(e) {
	e && (e.__c && (e.__c.__e = !0), e.__k && e.__k.some(te));
}
function ne(e, n, r) {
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
function re(e) {
	return typeof e != "object" || !e || e.__b > 0 ? e : _(e) ? e.map(re) : e.constructor === void 0 ? v({}, e) : null;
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
		for (d in x) g = x[d], d == "dangerouslySetInnerHTML" ? p = g : d == "children" || d in S || d == "value" && "defaultValue" in S || d == "checked" && "defaultChecked" in S || N(n, d, null, g, o);
		for (d in S) g = S[d], d == "children" ? h = g : d == "dangerouslySetInnerHTML" ? f = g : d == "value" ? v = g : d == "checked" ? b = g : l && typeof g != "function" || x[d] === g || N(n, d, g, x[d], o);
		if (f) l || p && (f.__html == p.__html || f.__html == n.innerHTML) || (n.innerHTML = f.__html), r.__k = [];
		else if (p && (n.innerHTML = ""), ee(r.type == "template" ? n.content : n, _(h) ? h : [h], r, i, a, C == "foreignObject" ? "http://www.w3.org/1999/xhtml" : o, s, c, s ? s[0] : i.__k && w(i, 0), l, u), s != null) for (d = s.length; d--;) y(s[d]);
		l && C != "textarea" || (d = "value", C == "progress" && v == null ? n.removeAttribute("value") : v != null && (v !== n[d] || C == "progress" && !v || C == "option" && v != x[d]) && N(n, d, v, x[d], o), d = "checked", b != null && b != n[d] && N(n, d, b, x[d], o));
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
	r == document && (r = document.documentElement), t.__ && t.__(n, r), o = (a = typeof i == "function") ? null : i && i.__k || r.__k, s = [], c = [], F(r, n = (!a && i || r).__k = b(S, null, [n]), o || m, m, r.namespaceURI, !a && i ? [i] : o ? null : r.firstChild ? e.call(r.childNodes) : null, s, !a && i ? i : o ? o.__e : r.firstChild, a, c), ne(s, n, c), n.props.children = null;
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
}, O.__r = 0, s = Math.random().toString(8), c = "__d" + s, l = "__a" + s, u = /(PointerCapture)$|Capture$/i, d = 0, f = P(!1), p = P(!0);
// node_modules/preact/hooks/dist/hooks.module.js
var se, R, ce, le, z = 0, ue = [], B = t, de = B.__b, V = B.__r, fe = B.diffed, H = B.__c, U = B.unmount, W = B.__;
function pe(e, t) {
	B.__h && B.__h(R, e, z || t), z = 0;
	var n = R.__H || (R.__H = {
		__: [],
		__h: []
	});
	return e >= n.__.length && n.__.push({}), n.__[e];
}
function G(e) {
	return z = 1, K(Se, e);
}
function K(e, t, n) {
	var r = pe(se++, 2);
	if (r.t = e, !r.__c && (r.__ = [n ? n(t) : Se(void 0, t), function(e) {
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
function me(e, t) {
	var n = pe(se++, 3);
	!B.__s && xe(n.__H, t) && (n.__ = e, n.u = t, R.__H.__h.push(n));
}
function q(e) {
	return z = 5, he(function() {
		return { current: e };
	}, []);
}
function he(e, t) {
	var n = pe(se++, 7);
	return xe(n.__H, t) && (n.__ = e(), n.__H = t, n.__h = e), n.__;
}
function J(e, t) {
	return z = 8, he(function() {
		return e;
	}, t);
}
function ge() {
	for (var e; e = ue.shift();) {
		var t = e.__H;
		if (e.__P && t) try {
			t.__h.some(ye), t.__h.some(be), t.__h = [];
		} catch (n) {
			t.__h = [], B.__e(n, e.__v);
		}
	}
}
B.__b = function(e) {
	R = null, de && de(e);
}, B.__ = function(e, t) {
	e && t.__k && t.__k.__m && (e.__m = t.__k.__m), W && W(e, t);
}, B.__r = function(e) {
	V && V(e), se = 0;
	var t = (R = e.__c).__H;
	t && (ce === R ? (t.__h = [], R.__h = [], t.__.some(function(e) {
		e.__N && (e.__ = e.__N), e.u = e.__N = void 0;
	})) : (t.__h.some(ye), t.__h.some(be), t.__h = [], se = 0)), ce = R;
}, B.diffed = function(e) {
	fe && fe(e);
	var t = e.__c;
	t && t.__H && (t.__H.__h.length && (ue.push(t) !== 1 && le === B.requestAnimationFrame || ((le = B.requestAnimationFrame) || ve)(ge)), t.__H.__.some(function(e) {
		e.u && (e.__H = e.u, e.u = void 0);
	})), ce = R = null;
}, B.__c = function(e, t) {
	t.some(function(e) {
		try {
			e.__h.some(ye), e.__h = e.__h.filter(function(e) {
				return !e.__ || be(e);
			});
		} catch (n) {
			t.some(function(e) {
				e.__h && (e.__h = []);
			}), t = [], B.__e(n, e.__v);
		}
	}), H && H(e, t);
}, B.unmount = function(e) {
	U && U(e);
	var t, n = e.__c;
	n && n.__H && (n.__H.__.some(function(e) {
		try {
			ye(e);
		} catch (e) {
			t = e;
		}
	}), n.__H = void 0, t && B.__e(t, n.__v));
};
var _e = typeof requestAnimationFrame == "function";
function ve(e) {
	var t, n = function() {
		clearTimeout(r), _e && cancelAnimationFrame(t), setTimeout(e);
	}, r = setTimeout(n, 35);
	_e && (t = requestAnimationFrame(n));
}
function ye(e) {
	var t = R, n = e.__c;
	typeof n == "function" && (e.__c = void 0, n()), R = t;
}
function be(e) {
	var t = R;
	e.__c = e.__(), R = t;
}
function xe(e, t) {
	return !e || e.length !== t.length || t.some(function(t, n) {
		return t !== e[n];
	});
}
function Se(e, t) {
	return typeof t == "function" ? t(e) : t;
}
var Ce = /* @__PURE__ */ new Set([
	"vi",
	"en",
	"fr",
	"de",
	"ru",
	"zh",
	"ja",
	"ko"
]), we = {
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
	},
	"err.boundary.title_prefix": {
		vi: "⚠️ Không thể hiển thị",
		en: "⚠️ Unable to render",
		fr: "⚠️ Impossible d'afficher",
		de: "⚠️ Darstellung fehlgeschlagen:",
		ru: "⚠️ Не удалось отобразить",
		zh: "⚠️ 无法渲染组件",
		ja: "⚠️ 表示できません:",
		ko: "⚠️ 표시할 수 없음:"
	},
	"err.boundary.default_name": {
		vi: "giao diện",
		en: "component",
		fr: "le composant",
		de: "Komponente",
		ru: "компонент",
		zh: "界面",
		ja: "コンポーネント",
		ko: "화면 구성 요소"
	},
	"err.boundary.subtitle": {
		vi: "Đã xảy ra lỗi ngoài ý muốn trong thành phần giao diện. Dữ liệu phiên làm việc của bạn vẫn an toàn.",
		en: "An unexpected UI error occurred in this panel. Your session data remains safe.",
		fr: "Une erreur d'interface inattendue s'est produite. Vos données de session restent intactes.",
		de: "In dieser Komponente ist ein unerwarteter UI-Fehler aufgetreten. Ihre Sitzungsdaten bleiben sicher.",
		ru: "Произошла непредвиденная ошибка интерфейса. Данные вашей сессии в безопасности.",
		zh: "界面组件发生意外错误，您的会话数据仍然安全。",
		ja: "UI コンポーネントで予期しないエラーが発生しました。セッションデータは安全です。",
		ko: "UI 구성 요소에서 예기치 않은 오류가 발생했습니다. 세션 데이터는 안전합니다."
	},
	"err.boundary.unknown": {
		vi: "Lỗi hiển thị không xác định.",
		en: "Unknown rendering error.",
		fr: "Erreur d'affichage inconnue.",
		de: "Unbekannter Darstellungsfehler.",
		ru: "Неизвестная ошибка отображения.",
		zh: "未知渲染错误。",
		ja: "不明なレンダリングエラー。",
		ko: "알 수 없는 렌더링 오류입니다."
	},
	"err.boundary.retry": {
		vi: "🔄 Thử tải lại thành phần",
		en: "🔄 Reload component",
		fr: "🔄 Recharger le composant",
		de: "🔄 Komponente neu laden",
		ru: "🔄 Перезагрузить компонент",
		zh: "🔄 重新加载组件",
		ja: "🔄 コンポーネントを再読み込み",
		ko: "🔄 구성 요소 다시 불러오기"
	},
	"ws.preset.general": {
		vi: "🤖 Trợ lý đa năng",
		en: "🤖 General Assistant",
		fr: "🤖 Assistant général",
		de: "🤖 Allround-Assistent",
		ru: "🤖 Универсальный",
		zh: "🤖 全能助手",
		ja: "🤖 汎用アシスタント",
		ko: "🤖 범용 어시스턴트"
	},
	"ws.preset.coder": {
		vi: "💻 Lập trình viên",
		en: "💻 Software Engineer",
		fr: "💻 Développeur",
		de: "💻 Entwickler",
		ru: "💻 Программист",
		zh: "💻 编程专家",
		ja: "💻 エンジニア",
		ko: "💻 개발자"
	},
	"ws.preset.reasoning": {
		vi: "🧠 Suy luận sâu",
		en: "🧠 Deep Reasoning",
		fr: "🧠 Raisonnement",
		de: "🧠 Tiefes Denken",
		ru: "🧠 Глубокая логика",
		zh: "🧠 深度推理",
		ja: "🧠 深い推論",
		ko: "🧠 심층 추론"
	},
	"ws.preset.translate": {
		vi: "🌐 Dịch thuật",
		en: "🌐 Translator",
		fr: "🌐 Traducteur",
		de: "🌐 Übersetzer",
		ru: "🌐 Переводчик",
		zh: "🌐 专业翻译",
		ja: "🌐 翻訳",
		ko: "🌐 번역가"
	},
	"ws.preset.summarize": {
		vi: "📄 Tóm tắt",
		en: "📄 Summarizer",
		fr: "📄 Résumé",
		de: "📄 Zusammenfassung",
		ru: "📄 Резюме",
		zh: "📄 内容摘要",
		ja: "📄 要約",
		ko: "📄 요약"
	},
	"ws.preset.rag": {
		vi: "📚 Hỏi đáp RAG",
		en: "📚 RAG Q&A",
		fr: "📚 Questions RAG",
		de: "📚 RAG-Fragen",
		ru: "📚 Вопросы RAG",
		zh: "📚 RAG 知识问答",
		ja: "📚 RAG 質問応答",
		ko: "📚 RAG 질의응답"
	},
	"ws.schema.summary": {
		vi: "📋 Tóm tắt",
		en: "📋 Summary",
		fr: "📋 Résumé",
		de: "📋 Zusammenfassung",
		ru: "📋 Резюме",
		zh: "📋 文档摘要",
		ja: "📋 要約",
		ko: "📋 요약"
	},
	"ws.schema.contract": {
		vi: "📄 Hợp đồng",
		en: "📄 Contract",
		fr: "📄 Contrat",
		de: "📄 Vertrag",
		ru: "📄 Договор",
		zh: "📄 合同抽取",
		ja: "📄 契約書",
		ko: "📄 계약서"
	},
	"ws.schema.nd13": {
		vi: "🛡️ Rủi ro NĐ13",
		en: "🛡️ Decree 13 PII",
		fr: "🛡️ Risque PII",
		de: "🛡️ PII-Compliance",
		ru: "🛡️ Аудит PII",
		zh: "🛡️ 隐私合规",
		ja: "🛡️ 個人情報監査",
		ko: "🛡️ 개인정보 점검"
	},
	"ws.schema.heading": {
		vi: "📐 Structured Output JSON Schema",
		en: "📐 Structured Output JSON Schema",
		fr: "📐 Schéma JSON structuré",
		de: "📐 Strukturiertes JSON-Schema",
		ru: "📐 Структурированная JSON-схема",
		zh: "📐 结构化输出 JSON Schema",
		ja: "📐 構造化出力 JSON Schema",
		ko: "📐 구조화 출력 JSON 스키마"
	},
	"ws.starter.rag.title": {
		vi: "📚 Hỏi đáp Tài liệu .vaidb",
		en: "📚 Query .vaidb Documents",
		fr: "📚 Interroger .vaidb",
		de: "📚 .vaidb-Dokumente abfragen",
		ru: "📚 Поиск по .vaidb",
		zh: "📚 检索 .vaidb 知识库",
		ja: "📚 .vaidb 文書を検索",
		ko: "📚 .vaidb 문서 질의응답"
	},
	"ws.starter.rag.sub": {
		vi: "Tìm kiếm lai ONNX + FTS5 kèm trích dẫn [1]",
		en: "Hybrid ONNX + FTS5 retrieval with citations [1]",
		fr: "Recherche hybride ONNX + FTS5 avec citations [1]",
		de: "Hybride ONNX + FTS5 Suche mit Quellen [1]",
		ru: "Гибридный поиск ONNX + FTS5 с цитатами [1]",
		zh: "ONNX + FTS5 混合检索并附来源引用 [1]",
		ja: "ONNX + FTS5 ハイブリッド検索・出典引用 [1]",
		ko: "ONNX + FTS5 하이브리드 검색 및 출처 인용 [1]"
	},
	"ws.starter.ft.title": {
		vi: "🚀 Kiến trúc Fine-Tuning",
		en: "🚀 Fine-Tuning Architecture",
		fr: "🚀 Architecture Fine-Tuning",
		de: "🚀 Fine-Tuning-Architektur",
		ru: "🚀 Архитектура Fine-Tuning",
		zh: "🚀 微调架构对比",
		ja: "🚀 ファインチューニング設計",
		ko: "🚀 파인튜닝 아키텍처"
	},
	"ws.starter.ft.sub": {
		vi: "So sánh QLoRA, DoRA, GRPO & VRAM",
		en: "Compare QLoRA, DoRA, GRPO & VRAM budgets",
		fr: "Comparer QLoRA, DoRA, GRPO & VRAM",
		de: "QLoRA, DoRA, GRPO & VRAM vergleichen",
		ru: "Сравнение QLoRA, DoRA, GRPO и VRAM",
		zh: "对比 QLoRA、DoRA、GRPO 与显存需求",
		ja: "QLoRA / DoRA / GRPO・VRAM 比較",
		ko: "QLoRA, DoRA, GRPO 및 VRAM 비교"
	},
	"ws.starter.nd13.title": {
		vi: "🛡️ Tuân thủ NĐ13 / DLP",
		en: "🛡️ Privacy & DLP Compliance",
		fr: "🛡️ Conformité RGPD / DLP",
		de: "🛡️ Datenschutz & DLP",
		ru: "🛡️ Комплаенс и DLP",
		zh: "🛡️ 隐私合规与 DLP",
		ja: "🛡️ プライバシー / DLP 準拠",
		ko: "🛡️ 개인정보 보호 / DLP"
	},
	"ws.starter.nd13.sub": {
		vi: "Thiết kế AI Privacy Gateway nội bộ",
		en: "Design an internal AI Privacy Gateway",
		fr: "Concevoir une passerelle de confidentialité IA",
		de: "Internes KI-Privacy-Gateway entwerfen",
		ru: "Архитектура корпоративного AI Privacy Gateway",
		zh: "设计企业内部 AI 隐私防护网关",
		ja: "社内向け AI プライバシーゲートウェイ設計",
		ko: "사내 AI 프라이버시 게이트웨이 설계"
	},
	"ws.starter.models.title": {
		vi: "⚡ Chọn Model HF / LoRA / Ollama",
		en: "⚡ Pick HF / LoRA / Ollama Model",
		fr: "⚡ Choisir Modèle HF / LoRA / Ollama",
		de: "⚡ HF / LoRA / Ollama Modell wählen",
		ru: "⚡ Выбрать модель HF / LoRA / Ollama",
		zh: "⚡ 选择 HF / LoRA / Ollama 模型",
		ja: "⚡ HF / LoRA / Ollama モデル選択",
		ko: "⚡ HF / LoRA / Ollama 모델 선택"
	},
	"ws.starter.models.sub": {
		vi: "Mở danh mục Qwen3, Gemma 3, Llama 4 & LoRA",
		en: "Browse Qwen3, Gemma 3, Llama 4 & LoRA catalog",
		fr: "Ouvrir le catalogue Qwen3, Gemma 3, Llama 4 & LoRA",
		de: "Katalog für Qwen3, Gemma 3, Llama 4 & LoRA öffnen",
		ru: "Каталог Qwen3, Gemma 3, Llama 4 и LoRA",
		zh: "打开 Qwen3、Gemma 3、Llama 4 与 LoRA 目录",
		ja: "Qwen3 / Gemma 3 / Llama 4・LoRA カタログを開く",
		ko: "Qwen3, Gemma 3, Llama 4 및 LoRA 카탈로그 열기"
	},
	"ws.thinking_status": {
		vi: "⏳ Đang suy luận...",
		en: "⏳ Generating response...",
		fr: "⏳ Génération en cours...",
		de: "⏳ Antwort wird generiert...",
		ru: "⏳ Генерация ответа...",
		zh: "⏳ 正在推理生成...",
		ja: "⏳ 推論中...",
		ko: "⏳ 응답 생성 중..."
	},
	"ws.uploading": {
		vi: "⏳ Đang nạp...",
		en: "⏳ Uploading...",
		fr: "⏳ Envoi...",
		de: "⏳ Hochladen...",
		ru: "⏳ Загрузка...",
		zh: "⏳ 上传中...",
		ja: "⏳ 取込中...",
		ko: "⏳ 업로드 중..."
	},
	"ws.delete": {
		vi: "Xóa",
		en: "Delete",
		fr: "Supprimer",
		de: "Löschen",
		ru: "Удалить",
		zh: "删除",
		ja: "削除",
		ko: "삭제"
	},
	"ws.download_dpo": {
		vi: "⬇️ Tải DPO (.jsonl)",
		en: "⬇️ Download DPO (.jsonl)",
		fr: "⬇️ Télécharger DPO (.jsonl)",
		de: "⬇️ DPO laden (.jsonl)",
		ru: "⬇️ Скачать DPO (.jsonl)",
		zh: "⬇️ 下载 DPO (.jsonl)",
		ja: "⬇️ DPO ダウンロード (.jsonl)",
		ko: "⬇️ DPO 다운로드 (.jsonl)"
	},
	"ws.prompts.heading": {
		vi: "📚 Thư viện Prompt Phòng ban",
		en: "📚 Department Prompt Library",
		fr: "📚 Bibliothèque de Prompts",
		de: "📚 Prompt-Bibliothek",
		ru: "📚 Библиотека промптов",
		zh: "📚 部门提示词库",
		ja: "📚 部署プロンプト集",
		ko: "📚 부서별 프롬프트 라이브러리"
	},
	"ws.prompts.empty": {
		vi: "Chưa có mẫu Prompt. Tạo tại mục Agents & DAG → Thư viện Prompt.",
		en: "No prompt templates yet. Create them in Agents & DAG → Prompt Library.",
		fr: "Aucun modèle de prompt. Créez-en dans Agents & DAG.",
		de: "Noch keine Vorlagen. Erstellen Sie diese unter Agents & DAG.",
		ru: "Шаблонов пока нет. Создайте их в Agents & DAG.",
		zh: "暂无提示词模板，请在 Agents & DAG → 提示词库中创建。",
		ja: "テンプレートがありません。Agents & DAG から作成できます。",
		ko: "프롬프트 템플릿이 없습니다. Agents & DAG에서 생성하세요."
	},
	"ws.prompts.default_dept": {
		vi: "Chung",
		en: "General",
		fr: "Général",
		de: "Allgemein",
		ru: "Общий",
		zh: "通用",
		ja: "共通",
		ko: "공통"
	},
	"ws.dpo.placeholder": {
		vi: "Nhập câu trả lời chuẩn (Chosen) để nạp cặp DPO vào Flywheel...",
		en: "Enter the ideal (Chosen) response to save a DPO pair to Flywheel...",
		fr: "Saisissez la réponse idéale (Chosen) pour le jeu DPO...",
		de: "Geben Sie die gewünschte (Chosen) Antwort für das DPO-Paar ein...",
		ru: "Введите эталонный ответ (Chosen) для сохранения пары DPO...",
		zh: "输入理想回答（Chosen）以将 DPO 偏好对写入数据飞轮...",
		ja: "理想的な回答（Chosen）を入力して DPO ペアを保存...",
		ko: "Flywheel DPO 쌍으로 저장할 모범 답변(Chosen)을 입력하세요..."
	},
	"ws.hitl.waiting": {
		vi: "⏸️ Chờ phê duyệt HITL:",
		en: "⏸️ Awaiting HITL approval:",
		fr: "⏸️ En attente d'approbation HITL :",
		de: "⏸️ Wartet auf HITL-Freigabe:",
		ru: "⏸️ Ожидает одобрения HITL:",
		zh: "⏸️ 等待人工审批 (HITL)：",
		ja: "⏸️ HITL 承認待ち:",
		ko: "⏸️ HITL 승인 대기:"
	},
	"ws.hitl.open_queue": {
		vi: "🔐 Mở Hàng đợi Phê duyệt HITL",
		en: "🔐 Open HITL Approval Queue",
		fr: "🔐 Ouvrir la file HITL",
		de: "🔐 HITL-Warteschlange öffnen",
		ru: "🔐 Открыть очередь HITL",
		zh: "🔐 打开 HITL 审批队列",
		ja: "🔐 HITL 承認キューを開く",
		ko: "🔐 HITL 승인 대기열 열기"
	},
	"ws.drawer.backend": {
		vi: "Backend",
		en: "Backend",
		fr: "Moteur",
		de: "Backend",
		ru: "Бэкенд",
		zh: "推理后端",
		ja: "バックエンド",
		ko: "백엔드"
	},
	"ws.drawer.model_path": {
		vi: "Model Path / ID",
		en: "Model Path / ID",
		fr: "Modèle / Chemin",
		de: "Modellpfad / ID",
		ru: "Путь / ID модели",
		zh: "模型路径 / ID",
		ja: "モデルパス / ID",
		ko: "모델 경로 / ID"
	},
	"ws.drawer.base_url": {
		vi: "Base URL (tùy chọn)",
		en: "Base URL (optional)",
		fr: "URL de base (optionnel)",
		de: "Base-URL (optional)",
		ru: "Base URL (опционально)",
		zh: "Base URL（可选）",
		ja: "Base URL（任意）",
		ko: "Base URL (선택)"
	},
	"ws.drawer.api_key": {
		vi: "API Key (lưu an toàn)",
		en: "API Key (stored securely)",
		fr: "Clé API (stockée en sécurité)",
		de: "API-Schlüssel (sicher gespeichert)",
		ru: "API-ключ (хранится безопасно)",
		zh: "API Key（加密保存）",
		ja: "API キー（安全に保存）",
		ko: "API 키 (안전 저장)"
	},
	"ws.drawer.api_key_placeholder": {
		vi: "Để trống nếu đã lưu...",
		en: "Leave blank if already saved...",
		fr: "Laisser vide si déjà enregistré...",
		de: "Leer lassen, falls bereits gespeichert...",
		ru: "Оставьте пустым, если уже сохранён...",
		zh: "如已保存请留空...",
		ja: "保存済みの場合は空欄...",
		ko: "이미 저장된 경우 비워두세요..."
	},
	"ws.drawer.system_prompt": {
		vi: "System Prompt",
		en: "System Prompt",
		fr: "System Prompt",
		de: "System-Prompt",
		ru: "Системный промпт",
		zh: "系统提示词",
		ja: "システムプロンプト",
		ko: "시스템 프롬프트"
	},
	"ws.drawer.hf_lab": {
		vi: "⚡ HF Catalog & LoRA Lab",
		en: "⚡ HF Catalog & LoRA Lab",
		fr: "⚡ Catalogue HF & LoRA Lab",
		de: "⚡ HF-Katalog & LoRA-Lab",
		ru: "⚡ Каталог HF и LoRA Lab",
		zh: "⚡ HF 模型目录与 LoRA 实验室",
		ja: "⚡ HF カタログ・LoRA ラボ",
		ko: "⚡ HF 카탈로그 & LoRA 랩"
	},
	"ws.tenant.global": {
		vi: "🏢 Global RAG",
		en: "🏢 Global RAG",
		fr: "🏢 RAG Global",
		de: "🏢 Globales RAG",
		ru: "🏢 Глобальный RAG",
		zh: "🏢 全局 RAG",
		ja: "🏢 グローバル RAG",
		ko: "🏢 글로벌 RAG"
	},
	"ws.schema.valid": {
		vi: "✅ JSON Schema Valid",
		en: "✅ JSON Schema Valid",
		fr: "✅ Schéma JSON valide",
		de: "✅ JSON-Schema gültig",
		ru: "✅ JSON-схема валидна",
		zh: "✅ JSON Schema 校验通过",
		ja: "✅ JSON Schema 検証 OK",
		ko: "✅ JSON 스키마 유효"
	},
	"ws.schema.errors": {
		vi: "lỗi",
		en: "errors",
		fr: "erreurs",
		de: "Fehler",
		ru: "ошибок",
		zh: "项错误",
		ja: "件のエラー",
		ko: "개 오류"
	},
	"ws.toggle_rail": {
		vi: "Ẩn / Hiện lịch sử",
		en: "Toggle history rail",
		fr: "Afficher / masquer l'historique",
		de: "Verlaufsleiste umschalten",
		ru: "Показать / скрыть историю",
		zh: "展开 / 收起历史栏",
		ja: "履歴パネル切替",
		ko: "기록 패널 전환"
	}
};
function Te() {
	try {
		if (typeof window < "u") {
			let e = window.evoI18n?.getLang?.()?.toLowerCase();
			if (e && Ce.has(e)) return e;
		}
		if (typeof document < "u") {
			let e = document.documentElement?.lang?.toLowerCase();
			if (e && Ce.has(e)) return e;
		}
		if (typeof localStorage < "u") {
			let e = localStorage.getItem("evonet_lang")?.toLowerCase();
			if (e && Ce.has(e)) return e;
		}
	} catch {}
	return "vi";
}
function Y(e, t = Te()) {
	if (typeof window < "u" && window.evoI18n) {
		let n = window.evoI18n.DICT?.[e];
		if (n) {
			if (window.evoI18n.getLang?.()?.toLowerCase() === t && typeof window.evoI18n.t == "function") {
				let t = window.evoI18n.t(e);
				if (t && t !== e) return t;
			}
			let r = n[t] || n.en || n.vi;
			if (r) return r;
		}
	}
	let n = we[e];
	return n && (n[t] || n.en || n.vi) || e;
}
function Ee() {
	let [e, t] = G(() => Te());
	return me(() => {
		let e = (e) => {
			let n = e.detail?.lang?.toLowerCase() || Te();
			Ce.has(n) && t(n);
		};
		return window.addEventListener("evonet:lang-changed", e), () => window.removeEventListener("evonet:lang-changed", e);
	}, []), {
		lang: e,
		t: (t) => Y(t, e)
	};
}
// node_modules/preact/jsx-runtime/dist/jsxRuntime.module.js
var De = 0;
Array.isArray;
function X(e, n, r, i, a, o) {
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
		__v: --De,
		__i: -1,
		__u: 0,
		__source: a,
		__self: o
	};
	if (typeof e == "function" && (s = e.defaultProps)) for (c in s) l[c] === void 0 && (l[c] = s[c]);
	return t.vnode && t.vnode(u), u;
}
// \0@oxc-project+runtime@0.161.0/helpers/esm/typeof.js
function Oe(e) {
	"@babel/helpers - typeof";
	return Oe = typeof Symbol == "function" && typeof Symbol.iterator == "symbol" ? function(e) {
		return typeof e;
	} : function(e) {
		return e && typeof Symbol == "function" && e.constructor === Symbol && e !== Symbol.prototype ? "symbol" : typeof e;
	}, Oe(e);
}
// \0@oxc-project+runtime@0.161.0/helpers/esm/toPrimitive.js
function ke(e, t) {
	if (Oe(e) != "object" || !e) return e;
	var n;
	if (typeof Symbol < "u" && (n = e[Symbol.toPrimitive]) !== void 0) {
		var r = n.call(e, t || "default");
		if (Oe(r) != "object") return r;
		throw TypeError("@@toPrimitive must return a primitive value.");
	}
	return (t === "string" ? String : Number)(e);
}
// \0@oxc-project+runtime@0.161.0/helpers/esm/toPropertyKey.js
function Ae(e) {
	var t = ke(e, "string");
	return Oe(t) == "symbol" ? t : t + "";
}
// \0@oxc-project+runtime@0.161.0/helpers/esm/defineProperty.js
function je(e, t, n) {
	return (t = Ae(t)) in e ? Object.defineProperty(e, t, {
		value: n,
		enumerable: !0,
		configurable: !0,
		writable: !0
	}) : e[t] = n, e;
}
// src/components/ErrorBoundary.tsx
var Me = class extends C {
	constructor(...e) {
		super(...e), je(this, "state", {
			hasError: !1,
			errorMessage: ""
		}), je(this, "handleReset", () => {
			this.setState({
				hasError: !1,
				errorMessage: ""
			});
		});
	}
	static getDerivedStateFromError(e) {
		return {
			hasError: !0,
			errorMessage: e instanceof Error ? e.message : String(e || "Unknown UI error")
		};
	}
	componentDidCatch(e) {
		let t = this.props.name || "StudioView";
		typeof console < "u" && typeof console.error == "function" && console.error(`[EvoNet-Studio ErrorBoundary:${t}]`, e);
	}
	render() {
		if (this.state.hasError) {
			let e = this.props.name || Y("err.boundary.default_name");
			return /* @__PURE__ */ X("div", {
				class: "card error-boundary-card",
				role: "alert",
				children: [
					/* @__PURE__ */ X("h3", {
						class: "card-title",
						children: [
							Y("err.boundary.title_prefix"),
							" ",
							e
						]
					}),
					/* @__PURE__ */ X("p", {
						class: "subtitle",
						children: Y("err.boundary.subtitle")
					}),
					/* @__PURE__ */ X("pre", {
						class: "console",
						children: this.state.errorMessage || Y("err.boundary.unknown")
					}),
					/* @__PURE__ */ X("div", {
						class: "btn-row",
						children: /* @__PURE__ */ X("button", {
							type: "button",
							class: "btn btn-outline",
							onClick: this.handleReset,
							children: Y("err.boundary.retry")
						})
					})
				]
			});
		}
		return this.props.children;
	}
};
// src/lib/api.ts
function Ne(e, t) {
	let n = t.toLowerCase();
	return Object.keys(e).some((e) => e.toLowerCase() === n);
}
function Pe(e = {}) {
	let t = {
		"X-Requested-With": "XMLHttpRequest",
		...e
	}, n = typeof window < "u" ? String(window.evoApp?.getEntToken?.() || "").trim() : "";
	return n && !Ne(t, "authorization") && !Ne(t, "x-api-key") && (t.Authorization = `Bearer ${n}`), t;
}
function Fe(e, t = {}) {
	Ne(t, "x-api-key") || e === 401 && window.evoEdition === "Enterprise" && window.evoApp?.requireLogin && window.evoApp.requireLogin();
}
function Ie(e, t) {
	let n = String(e || "").trim(), r = n.toLowerCase();
	return r.includes("admin role required") ? "Chức năng này chỉ dành cho Quản trị viên (Admin)." : r.includes("is read-only and cannot invoke") ? "Tài khoản vai trò Viewer chỉ có quyền xem, không thể thực hiện thao tác thay đổi dữ liệu." : r.includes("enterprise sso bearer token required") ? "Vui lòng đăng nhập Enterprise SSO để tiếp tục." : r.includes("license user limit reached") ? n.replace("License user limit reached", "Đã đạt giới hạn tài khoản của gói bản quyền") : r.includes("license tenant limit reached") ? n.replace("License tenant limit reached", "Đã đạt giới hạn Tenant của gói bản quyền") : n || (t === 401 ? "Phiên đăng nhập đã hết hạn hoặc thiếu xác thực (HTTP 401)." : t === 403 ? "Bạn không có quyền thực hiện thao tác này (HTTP 403)." : t === 429 ? "Quá nhiều yêu cầu trong thời gian ngắn, vui lòng thử lại sau (HTTP 429)." : t >= 500 ? `Lỗi máy chủ nội bộ (HTTP ${t}). Vui lòng thử lại.` : `Lỗi yêu cầu (HTTP ${t})`);
}
async function Le(e) {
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
	let n = Error(Ie(t, e.status));
	return n.status = e.status, n;
}
async function Z(e, t) {
	let n = await fetch(e, {
		credentials: "same-origin",
		headers: Pe(),
		signal: t
	});
	if (!n.ok) throw Fe(n.status), await Le(n);
	return await n.json();
}
async function Q(e, t = {}, n) {
	let r = await fetch(e, {
		method: "POST",
		credentials: "same-origin",
		headers: Pe({ "Content-Type": "application/json" }),
		body: JSON.stringify(t),
		signal: n
	});
	if (!r.ok) throw Fe(r.status), await Le(r);
	return await r.json();
}
async function Re(e) {
	let t = await fetch(e, {
		method: "DELETE",
		credentials: "same-origin",
		headers: Pe()
	});
	if (!t.ok) throw Fe(t.status), await Le(t);
	return await t.json();
}
async function ze(e, t) {
	let n = await fetch(e, {
		method: "POST",
		credentials: "same-origin",
		headers: Pe(),
		body: t
	});
	if (!n.ok) throw Fe(n.status), await Le(n);
	return await n.json();
}
function Be(e, t) {
	let n = "message", r = [];
	for (let t of e.split("\n")) t.startsWith("event:") ? n = t.slice(6).trim() : t.startsWith("data:") && r.push(t.slice(5).trim());
	let i = r.join("\n");
	if (i) try {
		t(n, JSON.parse(i));
	} catch {
		t(n, { raw: i });
	}
}
async function Ve(e, t, n, r) {
	let i = await fetch(e, {
		method: "POST",
		credentials: "same-origin",
		headers: Pe({ "Content-Type": "application/json" }),
		body: JSON.stringify(t),
		signal: r
	});
	if (!i.ok || !i.body) throw Fe(i.status), await Le(i);
	let a = i.body.getReader(), o = new TextDecoder("utf-8"), s = "";
	for (;;) {
		let { value: e, done: t } = await a.read();
		if (t) break;
		s += o.decode(e, { stream: !0 }).replace(/\r\n/g, "\n");
		let r = s.split("\n\n");
		s = r.pop() || "";
		for (let e of r) e.trim() && Be(e, n);
	}
	s.trim() && Be(s, n);
}
function He(e, t = "info") {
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
async function Ue(e, t = "Nội dung") {
	try {
		await navigator.clipboard.writeText(e), He(`Đã sao chép ${t}!`, "ok");
	} catch {
		let n = document.createElement("textarea");
		n.value = e, document.body.appendChild(n), n.select(), document.execCommand("copy"), n.remove(), He(`Đã sao chép ${t}!`, "ok");
	}
}
// src/components/ui.tsx
function $({ tone: e = "info", compact: t = !1, children: n }) {
	return /* @__PURE__ */ X("span", {
		class: `chip chip-${e === "accent" ? "info u-chip-accent" : e}${t ? " chip-compact" : ""}`,
		children: n
	});
}
function We({ label: e, value: t, maxVal: n = 1, suffix: r = "" }) {
	let i = Number(t), a = Number.isFinite(i), o = a ? Math.max(0, Math.min(100, i / n * 100)) : 0, s = o >= 75 ? "ok" : o >= 50 ? "warn" : "danger", c = a ? n === 1 ? `${(i * 100).toFixed(1)}%` : `${i.toFixed(2)}${r}` : "N/A", l = Math.round(o / 5) * 5;
	return /* @__PURE__ */ X("div", {
		class: "metric-card",
		children: [
			/* @__PURE__ */ X("div", {
				class: "metric-label",
				children: e
			}),
			/* @__PURE__ */ X("div", {
				class: "metric-val",
				children: c
			}),
			/* @__PURE__ */ X("div", {
				class: "bar-track",
				children: /* @__PURE__ */ X("div", { class: `bar-fill ${s} u-pct-${l}` })
			})
		]
	});
}
function Ge({ icon: e = "✨", title: t, subtitle: n, action: r }) {
	return /* @__PURE__ */ X("div", {
		class: "u-empty-state",
		children: [
			/* @__PURE__ */ X("div", {
				class: "u-empty-icon",
				"aria-hidden": "true",
				children: e
			}),
			/* @__PURE__ */ X("div", {
				class: "u-empty-title",
				children: t
			}),
			n && /* @__PURE__ */ X("p", {
				class: "u-empty-sub",
				children: n
			}),
			r && /* @__PURE__ */ X("div", {
				class: "u-empty-actions",
				children: r
			})
		]
	});
}
function Ke(e) {
	let t = [], n = /(`[^`]+`|\*\*[^*]+\*\*|\*[^*\n]+\*|\[\d{1,2}\])/g, r = 0, i, a = 0;
	for (; (i = n.exec(e)) !== null;) {
		i.index > r && t.push(e.slice(r, i.index));
		let n = i[0];
		n.startsWith("`") && n.endsWith("`") ? t.push(/* @__PURE__ */ X("code", {
			class: "md-inline-code",
			children: n.slice(1, -1)
		}, a++)) : n.startsWith("**") && n.endsWith("**") ? t.push(/* @__PURE__ */ X("strong", { children: n.slice(2, -2) }, a++)) : n.startsWith("*") && n.endsWith("*") ? t.push(/* @__PURE__ */ X("em", { children: n.slice(1, -1) }, a++)) : n.startsWith("[") && n.endsWith("]") ? t.push(/* @__PURE__ */ X("span", {
			class: "cite-inline",
			children: n
		}, a++)) : t.push(n), r = i.index + n.length;
	}
	return r < e.length && t.push(e.slice(r)), t;
}
function qe(e) {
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
			n.push(/* @__PURE__ */ X("div", {
				class: "md-code-wrap",
				children: [/* @__PURE__ */ X("div", {
					class: "md-code-head",
					children: [/* @__PURE__ */ X("span", {
						class: "md-code-lang",
						children: e
					}), /* @__PURE__ */ X("button", {
						type: "button",
						class: "btn-md-copy",
						onClick: () => {
							Ue(s, "Code");
						},
						children: "📋 Copy"
					})]
				}), /* @__PURE__ */ X("pre", {
					class: "md-pre",
					children: /* @__PURE__ */ X("code", { children: s })
				})]
			}, i++));
			continue;
		}
		if (a.startsWith("|") && a.endsWith("|") && r + 1 < t.length && /^\|[\s:|-]+\|$/.test(t[r + 1].trim())) {
			let e = a.slice(1, -1).split("|").map((e) => e.trim());
			r += 2;
			let o = [];
			for (; r < t.length && t[r].trim().startsWith("|") && t[r].trim().endsWith("|");) o.push(t[r].trim().slice(1, -1).split("|").map((e) => e.trim())), r += 1;
			n.push(/* @__PURE__ */ X("div", {
				class: "md-table-wrap",
				children: /* @__PURE__ */ X("table", { children: [/* @__PURE__ */ X("thead", { children: /* @__PURE__ */ X("tr", { children: e.map((e, t) => /* @__PURE__ */ X("th", { children: Ke(e) }, t)) }) }), /* @__PURE__ */ X("tbody", { children: o.map((e, t) => /* @__PURE__ */ X("tr", { children: e.map((e, t) => /* @__PURE__ */ X("td", { children: Ke(e) }, t)) }, t)) })] })
			}, i++));
			continue;
		}
		let o = a.match(/^(#{1,4})\s+(.+)$/);
		if (o) {
			let e = o[1].length, t = Ke(o[2]);
			e === 1 ? n.push(/* @__PURE__ */ X("h2", {
				class: "md-h",
				children: t
			}, i++)) : e === 2 ? n.push(/* @__PURE__ */ X("h3", {
				class: "md-h",
				children: t
			}, i++)) : e === 3 ? n.push(/* @__PURE__ */ X("h4", {
				class: "md-h",
				children: t
			}, i++)) : n.push(/* @__PURE__ */ X("h5", {
				class: "md-h",
				children: t
			}, i++)), r += 1;
		} else if (a.startsWith("> ")) n.push(/* @__PURE__ */ X("blockquote", {
			class: "md-quote",
			children: Ke(a.slice(2))
		}, i++)), r += 1;
		else if (/^[-*•]\s+/.test(a)) {
			let e = [];
			for (; r < t.length && /^[-*•]\s+/.test(t[r].trim());) e.push(t[r].trim().replace(/^[-*•]\s+/, "")), r += 1;
			n.push(/* @__PURE__ */ X("ul", {
				class: "md-list",
				children: e.map((e, t) => /* @__PURE__ */ X("li", { children: Ke(e) }, t))
			}, i++));
		} else if (/^\d+\.\s+/.test(a)) {
			let e = [];
			for (; r < t.length && /^\d+\.\s+/.test(t[r].trim());) e.push(t[r].trim().replace(/^\d+\.\s+/, "")), r += 1;
			n.push(/* @__PURE__ */ X("ol", {
				class: "md-list",
				children: e.map((e, t) => /* @__PURE__ */ X("li", { children: Ke(e) }, t))
			}, i++));
		} else n.push(/* @__PURE__ */ X("p", {
			class: "md-p",
			children: Ke(e)
		}, i++)), r += 1;
	}
	return n;
}
function Je({ text: e, thinkingLabel: t = "🧠 Quá trình suy luận (<think>)" }) {
	let n = String(e || ""), r = n.match(/<think>([\s\S]*?)(?:<\/think>|$)/i);
	if (!r) return /* @__PURE__ */ X("div", {
		class: "md-body",
		"data-no-i18n": "1",
		children: qe(n)
	});
	let i = r[1].trim(), a = n.replace(r[0], "").trim();
	return /* @__PURE__ */ X("div", {
		class: "md-body",
		"data-no-i18n": "1",
		children: [/* @__PURE__ */ X("details", {
			class: "pg-think-box",
			open: !0,
			children: [/* @__PURE__ */ X("summary", { children: t }), /* @__PURE__ */ X("div", {
				class: "pg-think-body",
				children: qe(i)
			})]
		}), a && qe(a)]
	});
}
function Ye({ citations: e, headerLabel: t = "📚 Nguồn trích dẫn" }) {
	return !Array.isArray(e) || e.length === 0 ? null : /* @__PURE__ */ X("div", {
		class: "citations-wrap",
		"data-no-i18n": "1",
		children: [/* @__PURE__ */ X("div", {
			class: "citations-title",
			children: [
				t,
				" (",
				e.length,
				")"
			]
		}), e.map((e, t) => {
			let n = e.index ?? t + 1, r = e.doc_id || "document", i = [];
			return e.page && i.push(`Trang ${e.page}`), e.has_table && i.push("📊 Bảng"), e.section_path && i.push(e.section_path), e.score != null && Number.isFinite(Number(e.score)) && i.push(`score ${Number(e.score).toFixed(3)}`), /* @__PURE__ */ X("details", {
				class: "citation-card",
				children: [/* @__PURE__ */ X("summary", { children: [
					/* @__PURE__ */ X("span", {
						class: "cite-badge",
						children: [
							"[",
							n,
							"]"
						]
					}),
					/* @__PURE__ */ X("strong", { children: r }),
					i.length > 0 && /* @__PURE__ */ X("span", {
						class: "u-cite-meta",
						children: i.join(" • ")
					})
				] }), /* @__PURE__ */ X("div", {
					class: "citation-body",
					children: e.text || e.snippet || ""
				})]
			}, t);
		})]
	});
}
// src/views/RagStudioView.tsx
function Xe({ bridge: e = {} }) {
	let { t } = Ee(), [n, r] = G("vaidb"), [i, a] = G(null), [o, s] = G("multilingual-e5-small-int8"), [c, l] = G(!1), [u, d] = G(!1), [f, p] = G("evonet_guide"), [m, h] = G(300), [g, _] = G("EvoNet-Studio là nền tảng LLMOps được phát triển trên framework vietnamese-ai v31.3.0. Hệ thống sử dụng KhoTriThucVAIDB hỗ trợ tìm kiếm lai HNSW và đánh giá RAGAS."), [v, y] = G("Sẵn sàng..."), [b, x] = G(!1), [C, w] = G(!1), T = q(null), [E, D] = G([]), [O, ee] = G(""), [k, A] = G(""), [j, M] = G([]), [N, P] = G(!1), [F, te] = G("EvoNet-Studio sử dụng kho tri thức nào?"), [ne, re] = G(3), [ie, ae] = G(!1), [I, oe] = G(null), [L, se] = G(null), [R, ce] = G([]), [le, z] = G("mac_dinh"), [ue, B] = G("Sẵn sàng xuất dữ liệu DPO từ các đánh giá 👍/👎 trong AI Workspace..."), [de, V] = G("outputs/workspace_dpo_dataset.jsonl"), fe = q(null), H = J((t, n = "info") => {
		e.toast ? e.toast(t, n) : He(t, n);
	}, [e]), U = J(async () => {
		try {
			let [e, t, n, r] = await Promise.all([
				Z("/api/rag/stats"),
				Z("/api/rag/documents"),
				Z("/api/rag/graph"),
				Z("/api/workspaces")
			]);
			y(JSON.stringify(e, null, 2)), e?.embedding_status && a(e.embedding_status), D(t.documents || []), se(n);
			let i = r.workspaces || [];
			ce(i), i.length > 0 && !i.some((e) => (e.ma_workspace || e.id) === le) && z(i[0].ma_workspace || i[0].id || "mac_dinh");
		} catch (e) {
			H(e instanceof Error ? e.message : String(e), "error");
		}
	}, [H, le]);
	me(() => {
		U();
	}, [U]), me(() => {
		n === "graph-dpo" && L && fe.current && e.drawKnowledgeGraph && e.drawKnowledgeGraph(fe.current, L);
	}, [
		n,
		L,
		e
	]);
	let W = async () => {
		l(!0);
		try {
			let e = await Q("/api/rag/embedding/setup", {
				preset_or_path: o,
				auto_reindex: !0
			});
			y(JSON.stringify(e, null, 2)), e.embedding_status && a(e.embedding_status), H(`Đã kích hoạt ONNX CPU Embedding (${o})!`, "ok"), await U();
		} catch (e) {
			H(e instanceof Error ? e.message : String(e), "error");
		} finally {
			l(!1);
		}
	}, pe = async () => {
		d(!0);
		try {
			let e = await Q("/api/rag/reindex", {});
			y(JSON.stringify(e, null, 2)), e.embedding_status && a(e.embedding_status), H(`Đã Re-index ${e.reindexed_chunks ?? 0} chunks (${e.dim ?? "?"}d) & đồng bộ FTS5!`, "ok"), await U();
		} catch (e) {
			H(e instanceof Error ? e.message : String(e), "error");
		} finally {
			d(!1);
		}
	}, K = async () => {
		try {
			let e = await Q("/api/rag/ingest-text", {
				doc_id: f.trim() || "evonet_doc",
				text: g,
				max_chars: Number(m) || 300
			});
			y(JSON.stringify(e, null, 2)), H(`Đã nạp ${e.chunks ?? 0} chunks vào .vaidb!`, "ok"), await U();
		} catch (e) {
			H(e instanceof Error ? e.message : String(e), "error");
		}
	}, ge = async (e) => {
		let t = Array.from(e);
		if (t.length) {
			w(!0);
			try {
				for (let e of t) {
					let t = new FormData();
					t.append("file", e), t.append("chunk_size", String(Number(m) || 300));
					let n = await ze("/api/rag/upload", t);
					y(JSON.stringify(n, null, 2)), H(`Đã nạp tệp ${e.name} (${n.format || "file"}${n.ocr_used ? " • OCR" : ""}, ${n.chunks ?? 0} chunks)!`, "ok");
				}
				await U();
			} catch (e) {
				H(e instanceof Error ? e.message : String(e), "error");
			} finally {
				w(!1), T.current && (T.current.value = "");
			}
		}
	}, _e = async () => {
		try {
			let e = await Q("/api/rag/build-hnsw", {});
			y(JSON.stringify(e, null, 2)), H("Đã xây dựng chỉ mục HNSW bền vững!", "ok");
		} catch (e) {
			H(e instanceof Error ? e.message : String(e), "error");
		}
	}, ve = async (e) => {
		A(e), P(!0);
		try {
			let t = await Z(`/api/rag/documents/${encodeURIComponent(e)}/chunks?limit=50`);
			M(t.chunks || []);
		} catch (e) {
			H(e instanceof Error ? e.message : String(e), "error");
		} finally {
			P(!1);
		}
	}, ye = async (t) => {
		if (!e.uiConfirm || await e.uiConfirm(`Xác nhận xóa tài liệu '${t}' cùng toàn bộ vector chunks khỏi .vaidb?`, { danger: !0 })) try {
			let e = await Re(`/api/rag/documents/${encodeURIComponent(t)}`);
			H(`Đã xóa '${t}' (${e.deleted_chunks ?? 0} chunks)!`, "ok"), k === t && (A(""), M([])), await U();
		} catch (e) {
			H(e instanceof Error ? e.message : String(e), "error");
		}
	}, be = async () => {
		ae(!0);
		try {
			let e = await Q("/api/rag/query", {
				question: F,
				top_k: Number(ne) || 3,
				evaluate_ragas: !0
			});
			oe(e);
		} catch (e) {
			H(e instanceof Error ? e.message : String(e), "error");
		} finally {
			ae(!1);
		}
	}, xe = () => {
		window.evoUI?.setPendingWorkspaceIntent({ enableRag: !0 }), e.navigate ? e.navigate("playground") : window.evoApp?.navigate && window.evoApp.navigate("playground");
	}, Se = async () => {
		try {
			let e = await Q("/api/workspaces/export-dpo", { workspace_id: le || null });
			B(JSON.stringify(e, null, 2)), e.duong_dan && V(e.duong_dan), H("Đã xuất DPO dataset từ Workspace!", "ok");
		} catch (e) {
			H(e instanceof Error ? e.message : String(e), "error");
		}
	}, Ce = he(() => {
		let e = O.trim().toLowerCase();
		return e ? E.filter((t) => t.doc_id.toLowerCase().includes(e) || String(t.format || "").toLowerCase().includes(e)) : E;
	}, [E, O]), we = he(() => I ? Array.isArray(I.citations) && I.citations.length > 0 ? I.citations : (I.sources || []).map((e, t) => ({
		index: t + 1,
		doc_id: e.metadata?.ma_tai_lieu || e.metadata?.filename || e.ma || `chunk_${t + 1}`,
		page: e.metadata?.page,
		score: e.diem,
		text: e.metadata?.noi_dung || e.noi_dung || e.text || ""
	})) : [], [I]), Te = i?.mode === "dense", Y = I?.ragas || {};
	return /* @__PURE__ */ X("div", {
		class: "u-rag-root",
		"data-preact-root": "1",
		children: [
			/* @__PURE__ */ X("div", {
				class: "u-rag-toprow",
				children: [/* @__PURE__ */ X("div", {
					class: "subtabs",
					role: "tablist",
					children: [/* @__PURE__ */ X("button", {
						type: "button",
						role: "tab",
						"aria-selected": n === "vaidb" ? "true" : "false",
						"aria-controls": "sub-vaidb",
						class: `subtab-btn${n === "vaidb" ? " active" : ""}`,
						"data-sub": "vaidb",
						onClick: () => r("vaidb"),
						children: t("rag.tab.kb")
					}), /* @__PURE__ */ X("button", {
						type: "button",
						role: "tab",
						"aria-selected": n === "graph-dpo" ? "true" : "false",
						"aria-controls": "sub-graph-dpo",
						class: `subtab-btn${n === "graph-dpo" ? " active" : ""}`,
						"data-sub": "graph-dpo",
						onClick: () => r("graph-dpo"),
						children: t("rag.tab.graph")
					})]
				}), /* @__PURE__ */ X("button", {
					type: "button",
					class: "btn btn-sm btn-ok",
					id: "btn-rag-open-workspace",
					onClick: xe,
					children: t("rag.open_workspace")
				})]
			}),
			/* @__PURE__ */ X("div", {
				class: `subpanel${n === "vaidb" ? " active" : ""}`,
				id: "sub-vaidb",
				role: "tabpanel",
				"aria-hidden": n === "vaidb" ? "false" : "true",
				children: [
					/* @__PURE__ */ X("div", {
						class: "card u-rag-engine-card",
						id: "rag-embed-card",
						children: [
							/* @__PURE__ */ X("div", {
								class: "u-card-head",
								children: [/* @__PURE__ */ X("h3", { children: t("rag.engine_title") }), /* @__PURE__ */ X("div", {
									class: "u-badge-row",
									id: "rag-embed-badges",
									children: i ? /* @__PURE__ */ X(S, { children: [
										/* @__PURE__ */ X($, {
											tone: Te ? "ok" : "warn",
											children: Te ? `🧠 ${i.provider || "dense"}: ${i.model_id || i.backend || "dense"} (${i.dim ?? "?"}d)` : `⚠️ Hash Fallback (${i.dim ?? 384}d)`
										}),
										/* @__PURE__ */ X($, {
											tone: i.fts5_enabled ? "info" : "warn",
											children: i.fts5_enabled ? `⚡ SQLite FTS5 BM25 (${i.fts5_chunk_count ?? 0} chunks)` : "BM25 Fallback"
										}),
										/* @__PURE__ */ X($, {
											tone: "info",
											children: "📑 Table-Aware"
										}),
										i.reindex_required && /* @__PURE__ */ X($, {
											tone: "danger",
											children: "🔄 Cần Re-index"
										})
									] }) : /* @__PURE__ */ X($, {
										tone: "info",
										children: "⏳ Checking..."
									})
								})]
							}),
							/* @__PURE__ */ X("p", {
								class: "subtitle u-rag-embed-msg",
								id: "rag-embed-msg",
								children: i?.warning ? i.warning : i ? `Đang chạy nhúng ngữ nghĩa thực (${i.backend || i.model_id}, ${i.dim} chiều) kết hợp SQLite FTS5 BM25 không giới hạn số chunk & Table-Aware Chunking.` : "Đang kiểm tra trạng thái bộ nhúng..."
							}),
							/* @__PURE__ */ X("div", {
								class: "u-rag-engine-controls",
								children: [
									/* @__PURE__ */ X("div", { children: [/* @__PURE__ */ X("label", {
										for: "rag-onnx-preset",
										children: "Mô hình ONNX CPU INT8 (Không cần GPU/PyTorch)"
									}), /* @__PURE__ */ X("select", {
										id: "rag-onnx-preset",
										value: o,
										onChange: (e) => s(e.currentTarget.value),
										children: [
											/* @__PURE__ */ X("option", {
												value: "multilingual-e5-small-int8",
												children: "Multilingual E5-Small INT8 (384d • ~129MB • Khuyến nghị VN)"
											}),
											/* @__PURE__ */ X("option", {
												value: "minilm-l12-v2-int8",
												children: "Multilingual MiniLM-L12-v2 INT8 (384d • ~129MB)"
											}),
											/* @__PURE__ */ X("option", {
												value: "bge-m3-int8",
												children: "BAAI BGE-M3 INT8 (1024d • ~558MB • Chính xác cao)"
											})
										]
									})] }),
									/* @__PURE__ */ X("button", {
										type: "button",
										class: "btn btn-ok",
										id: "btn-rag-onnx-setup",
										disabled: c,
										onClick: () => void W(),
										children: c ? "⏳ Đang tải & nạp ONNX CPU..." : t("rag.onnx_setup")
									}),
									/* @__PURE__ */ X("button", {
										type: "button",
										class: `btn ${i?.reindex_required ? "btn-ok" : "btn-outline"}`,
										id: "btn-rag-reindex",
										disabled: u,
										onClick: () => void pe(),
										children: u ? "⏳ Đang Re-index..." : t("rag.reindex")
									})
								]
							})
						]
					}),
					/* @__PURE__ */ X("div", {
						class: "grid-2 u-rag-main-grid",
						children: [/* @__PURE__ */ X("div", {
							class: "card",
							children: [
								/* @__PURE__ */ X("h3", { children: t("rag.ingest_title") }),
								/* @__PURE__ */ X("div", {
									class: `u-dropzone${b ? " is-dragging" : ""}`,
									onDragOver: (e) => {
										e.preventDefault(), x(!0);
									},
									onDragLeave: () => x(!1),
									onDrop: (e) => {
										e.preventDefault(), x(!1), e.dataTransfer?.files?.length && ge(e.dataTransfer.files);
									},
									onClick: () => T.current?.click(),
									children: [/* @__PURE__ */ X("input", {
										ref: T,
										type: "file",
										id: "rag-file",
										class: "u-sr-file",
										multiple: !0,
										accept: ".pdf,.docx,.xlsx,.pptx,.csv,.tsv,.txt,.md,.json,.jsonl,.png,.jpg,.jpeg,.webp",
										onChange: (e) => {
											let t = e.currentTarget.files;
											t && t.length && ge(t);
										}
									}), /* @__PURE__ */ X("div", {
										class: "u-dropzone-text",
										children: C ? "⏳ Đang trích xuất & lập chỉ mục..." : t("rag.dropzone")
									})]
								}),
								/* @__PURE__ */ X("div", {
									class: "form-row u-mt-sm",
									children: [/* @__PURE__ */ X("div", { children: [/* @__PURE__ */ X("label", {
										for: "rag-doc-id",
										children: "Mã tài liệu"
									}), /* @__PURE__ */ X("input", {
										type: "text",
										id: "rag-doc-id",
										value: f,
										onInput: (e) => p(e.currentTarget.value)
									})] }), /* @__PURE__ */ X("div", { children: [/* @__PURE__ */ X("label", {
										for: "rag-chunk",
										children: "Chunk Size"
									}), /* @__PURE__ */ X("input", {
										type: "number",
										id: "rag-chunk",
										min: 50,
										max: 2e3,
										value: m,
										onInput: (e) => h(Number(e.currentTarget.value) || 300)
									})] })]
								}),
								/* @__PURE__ */ X("div", {
									class: "field",
									children: [/* @__PURE__ */ X("label", {
										for: "rag-text",
										children: "Hoặc dán văn bản trực tiếp"
									}), /* @__PURE__ */ X("textarea", {
										id: "rag-text",
										rows: 3,
										value: g,
										onInput: (e) => _(e.currentTarget.value)
									})]
								}),
								/* @__PURE__ */ X("div", {
									class: "btn-row",
									children: [
										/* @__PURE__ */ X("button", {
											type: "button",
											class: "btn btn-ok",
											id: "btn-rag-ingest",
											onClick: () => void K(),
											children: t("rag.btn_ingest")
										}),
										/* @__PURE__ */ X("button", {
											type: "button",
											class: "btn btn-outline",
											id: "btn-rag-hnsw",
											onClick: () => void _e(),
											children: t("rag.btn_hnsw")
										}),
										/* @__PURE__ */ X("button", {
											type: "button",
											class: "btn btn-outline",
											id: "btn-rag-stats",
											onClick: () => void U(),
											children: "📊 Refresh"
										})
									]
								}),
								/* @__PURE__ */ X("details", {
									class: "raw-json u-mt-sm",
									children: [/* @__PURE__ */ X("summary", { children: "Xem log trạng thái kho .vaidb" }), /* @__PURE__ */ X("div", {
										class: "console u-console-sm",
										id: "rag-status",
										children: v
									})]
								})
							]
						}), /* @__PURE__ */ X("div", {
							class: "card",
							children: [
								/* @__PURE__ */ X("div", {
									class: "u-card-head",
									children: [/* @__PURE__ */ X("h3", { children: [
										t("rag.docs_title"),
										" ",
										/* @__PURE__ */ X($, {
											tone: "info",
											compact: !0,
											children: E.length
										})
									] }), /* @__PURE__ */ X("button", {
										type: "button",
										class: "btn btn-sm btn-outline",
										id: "btn-rag-docs-refresh",
										onClick: () => void U(),
										children: "🔄"
									})]
								}),
								/* @__PURE__ */ X("div", {
									class: "field u-mb-sm",
									children: /* @__PURE__ */ X("input", {
										type: "search",
										id: "rag-docs-search",
										placeholder: t("rag.docs_filter"),
										value: O,
										onInput: (e) => ee(e.currentTarget.value)
									})
								}),
								/* @__PURE__ */ X("div", {
									class: "table-wrap u-table-scroll",
									children: /* @__PURE__ */ X("table", { children: [/* @__PURE__ */ X("thead", { children: /* @__PURE__ */ X("tr", { children: [
										/* @__PURE__ */ X("th", { children: "Mã tài liệu / Tệp" }),
										/* @__PURE__ */ X("th", { children: "Định dạng" }),
										/* @__PURE__ */ X("th", { children: "Chunks" }),
										/* @__PURE__ */ X("th", { children: "Size" }),
										/* @__PURE__ */ X("th", {
											class: "u-ta-right",
											children: "Thao tác"
										})
									] }) }), /* @__PURE__ */ X("tbody", {
										id: "rag-docs-tbody",
										children: Ce.length === 0 ? /* @__PURE__ */ X("tr", { children: /* @__PURE__ */ X("td", {
											colSpan: 5,
											class: "u-table-empty",
											children: "Chưa có tài liệu nào khớp bộ lọc. Hãy kéo-thả tệp hoặc nạp văn bản ở bên trái."
										}) }) : Ce.map((e) => {
											let t = e.size_bytes ? `${Math.max(1, Math.round(e.size_bytes / 1024))} KB` : "-";
											return /* @__PURE__ */ X("tr", {
												class: k === e.doc_id ? "u-row-selected" : "",
												children: [
													/* @__PURE__ */ X("td", { children: /* @__PURE__ */ X("code", { children: e.doc_id }) }),
													/* @__PURE__ */ X("td", { children: [
														/* @__PURE__ */ X($, {
															tone: "info",
															compact: !0,
															children: String(e.format || "text").toUpperCase()
														}),
														" ",
														e.ocr_used && /* @__PURE__ */ X($, {
															tone: "warn",
															compact: !0,
															children: "OCR"
														})
													] }),
													/* @__PURE__ */ X("td", { children: /* @__PURE__ */ X("strong", { children: e.chunks }) }),
													/* @__PURE__ */ X("td", { children: /* @__PURE__ */ X("small", {
														class: "u-muted",
														children: t
													}) }),
													/* @__PURE__ */ X("td", {
														class: "u-ta-right u-nowrap",
														children: [
															/* @__PURE__ */ X("button", {
																type: "button",
																class: "btn btn-sm btn-outline",
																onClick: () => void ve(e.doc_id),
																children: "👁️ Chunks"
															}),
															" ",
															/* @__PURE__ */ X("button", {
																type: "button",
																class: "btn btn-sm btn-danger",
																onClick: () => void ye(e.doc_id),
																children: "🗑️"
															})
														]
													})
												]
											}, e.doc_id);
										})
									})] })
								}),
								k && /* @__PURE__ */ X("div", {
									class: "u-chunk-inspector",
									id: "rag-chunks-viewer",
									children: [/* @__PURE__ */ X("div", {
										class: "u-card-head",
										children: [/* @__PURE__ */ X("strong", {
											id: "rag-chunks-title",
											class: "u-accent-text",
											children: [
												"👁️ Chunks: ",
												k,
												" (",
												j.length,
												")"
											]
										}), /* @__PURE__ */ X("button", {
											type: "button",
											class: "btn btn-sm btn-outline",
											id: "btn-rag-chunks-close",
											onClick: () => {
												A(""), M([]);
											},
											children: "✕"
										})]
									}), /* @__PURE__ */ X("div", {
										class: "u-chunk-list",
										id: "rag-chunks-body",
										"data-no-i18n": "1",
										children: N ? /* @__PURE__ */ X("div", {
											class: "subtitle",
											children: "⏳ Đang tải chunks..."
										}) : j.length === 0 ? /* @__PURE__ */ X("div", {
											class: "subtitle",
											children: "(Không có chunk)"
										}) : j.map((e) => /* @__PURE__ */ X("div", {
											class: "u-chunk-card",
											children: [/* @__PURE__ */ X("div", {
												class: "u-chunk-meta",
												children: [
													/* @__PURE__ */ X($, {
														tone: "info",
														compact: !0,
														children: ["#", e.index]
													}),
													e.page && /* @__PURE__ */ X($, {
														tone: "ok",
														compact: !0,
														children: ["Trang ", e.page]
													}),
													e.has_table && /* @__PURE__ */ X($, {
														tone: "warn",
														compact: !0,
														children: "📊 Bảng"
													}),
													e.section_path && /* @__PURE__ */ X("span", {
														class: "u-chunk-sec",
														children: ["Mục: ", e.section_path]
													}),
													/* @__PURE__ */ X("span", {
														class: "u-muted u-ml-auto",
														children: [e.char_count, " ký tự"]
													})
												]
											}), /* @__PURE__ */ X("pre", {
												class: "u-chunk-text",
												children: e.text
											})]
										}, e.index))
									})]
								})
							]
						})]
					}),
					/* @__PURE__ */ X("div", {
						class: "card",
						children: [
							/* @__PURE__ */ X("h3", { children: t("rag.ask_title") }),
							/* @__PURE__ */ X("div", {
								class: "u-rag-ask-row",
								children: [
									/* @__PURE__ */ X("div", { children: [/* @__PURE__ */ X("label", {
										for: "rag-q",
										children: "Câu hỏi kiểm thử kho tài liệu"
									}), /* @__PURE__ */ X("input", {
										type: "text",
										id: "rag-q",
										value: F,
										onInput: (e) => te(e.currentTarget.value),
										onKeyDown: (e) => {
											e.key === "Enter" && be();
										}
									})] }),
									/* @__PURE__ */ X("div", { children: [/* @__PURE__ */ X("label", {
										for: "rag-topk",
										children: "Top-K"
									}), /* @__PURE__ */ X("input", {
										type: "number",
										id: "rag-topk",
										min: 1,
										max: 10,
										value: ne,
										onInput: (e) => re(Number(e.currentTarget.value) || 3)
									})] }),
									/* @__PURE__ */ X("button", {
										type: "button",
										class: "btn btn-ok",
										id: "btn-rag-ask",
										disabled: ie,
										onClick: () => void be(),
										children: ie ? "⏳..." : t("rag.btn_ask")
									})
								]
							}),
							/* @__PURE__ */ X("div", {
								id: "rag-visual",
								class: "u-mt-md",
								children: I && /* @__PURE__ */ X(S, { children: [
									/* @__PURE__ */ X("div", {
										class: "surface-box u-mb-md",
										children: [/* @__PURE__ */ X("div", {
											class: "u-badge-row u-mb-sm",
											children: [
												I.embedding_status?.mode === "dense" && /* @__PURE__ */ X($, {
													tone: "ok",
													children: ["🧠 ", I.embedding_status.model_id || I.embedding_status.backend]
												}),
												I.lexical_engine === "sqlite_fts5_bm25" && /* @__PURE__ */ X($, {
													tone: "info",
													children: "⚡ Hybrid RRF + SQLite FTS5"
												}),
												I.citation_verification && /* @__PURE__ */ X($, {
													tone: I.citation_verification.citation_status === "verified" ? "ok" : I.citation_verification.citation_status === "partial" ? "warn" : "danger",
													children: [
														"🔍 Trích dẫn: ",
														I.citation_verification.citation_status,
														" (",
														Math.round((I.citation_verification.grounded_ratio || 0) * 100),
														"%)"
													]
												}),
												Array.isArray(I.graph_context) && I.graph_context.length > 0 && /* @__PURE__ */ X($, {
													tone: "info",
													children: [
														"🕸️ GraphRAG: ",
														I.graph_context.length,
														" bộ ba"
													]
												})
											]
										}), /* @__PURE__ */ X(Je, {
											text: I.answer || "Không có phản hồi.",
											thinkingLabel: t("rag.thinking")
										})]
									}),
									/* @__PURE__ */ X("div", {
										class: "metric-grid",
										children: [
											/* @__PURE__ */ X(We, {
												label: "Tổng điểm RAGAS",
												value: Y.diem_ragas ?? Y.ragas_score
											}),
											/* @__PURE__ */ X(We, {
												label: "Faithfulness",
												value: Y.do_trung_thuc ?? Y.faithfulness
											}),
											/* @__PURE__ */ X(We, {
												label: "Answer Relevancy",
												value: Y.do_lien_quan_tra_loi ?? Y.answer_relevancy
											}),
											/* @__PURE__ */ X(We, {
												label: "Context Precision",
												value: Y.do_chinh_xac_ngu_canh ?? Y.context_precision
											}),
											/* @__PURE__ */ X(We, {
												label: "Context Recall",
												value: Y.do_phu_ngu_canh ?? Y.context_recall
											})
										]
									}),
									/* @__PURE__ */ X(Ye, {
										citations: we,
										headerLabel: t("rag.citations_header")
									})
								] })
							}),
							/* @__PURE__ */ X("details", {
								class: "raw-json u-mt-sm",
								children: [/* @__PURE__ */ X("summary", { children: "Xem Raw JSON phản hồi RAG & RAGAS" }), /* @__PURE__ */ X("div", {
									class: "console u-console-sm",
									id: "rag-answer",
									children: I ? JSON.stringify(I, null, 2) : "Kết quả trả lời, nguồn trích dẫn và điểm RAGAS sẽ xuất hiện tại đây..."
								})]
							})
						]
					})
				]
			}),
			/* @__PURE__ */ X("div", {
				class: `subpanel${n === "graph-dpo" ? " active" : ""}`,
				id: "sub-graph-dpo",
				role: "tabpanel",
				"aria-hidden": n === "graph-dpo" ? "false" : "true",
				children: /* @__PURE__ */ X("div", {
					class: "grid-2",
					children: [/* @__PURE__ */ X("div", {
						class: "card",
						children: [/* @__PURE__ */ X("div", {
							class: "u-card-head",
							children: [/* @__PURE__ */ X("h3", { children: "🕸️ Đồ thị Tri thức Thực (GraphExtractor + NetworkXStore)" }), /* @__PURE__ */ X("button", {
								type: "button",
								class: "btn btn-sm btn-outline",
								id: "btn-reload-graph",
								onClick: () => void U(),
								children: "🔄 Vẽ lại"
							})]
						}), /* @__PURE__ */ X("canvas", {
							ref: fe,
							id: "rag-graph-canvas",
							class: "chart-canvas",
							width: 560,
							height: 310
						})]
					}), /* @__PURE__ */ X("div", {
						class: "card",
						children: [
							/* @__PURE__ */ X("h3", { children: "📦 Xuất DPO Dataset từ AI Workspace (SQLite)" }),
							/* @__PURE__ */ X("p", {
								class: "subtitle u-mb-md",
								children: [
									"Toàn bộ cuộc trò chuyện Workspace & đánh giá 👍/👎/✏️ Sửa đã được hợp nhất về ",
									/* @__PURE__ */ X("strong", { children: "AI Workspace" }),
									" để tránh trùng lặp giao diện. Bạn có thể xuất dữ liệu DPO trực tiếp tại đây hoặc ngay trong thanh bên của AI Workspace."
								]
							}),
							R.length === 0 ? /* @__PURE__ */ X(Ge, {
								icon: "🗂️",
								title: "Chưa có Workspace SQLite",
								subtitle: "Mở AI Workspace → chế độ Workspace DPO để tạo phiên hỏi đáp có lưu đánh giá.",
								action: /* @__PURE__ */ X("button", {
									type: "button",
									class: "btn btn-ok btn-sm",
									onClick: xe,
									children: t("rag.open_workspace")
								})
							}) : /* @__PURE__ */ X(S, { children: [
								/* @__PURE__ */ X("div", {
									class: "field",
									children: [/* @__PURE__ */ X("label", {
										for: "rag-dpo-ws",
										children: "Chọn Workspace nguồn"
									}), /* @__PURE__ */ X("select", {
										id: "rag-dpo-ws",
										value: le,
										onChange: (e) => z(e.currentTarget.value),
										children: R.map((e) => {
											let t = e.ma_workspace || e.id || "mac_dinh";
											return /* @__PURE__ */ X("option", {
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
								/* @__PURE__ */ X("div", {
									class: "btn-row",
									children: [
										/* @__PURE__ */ X("button", {
											type: "button",
											class: "btn btn-ok btn-sm",
											onClick: () => void Se(),
											children: "📦 Xuất DPO từ Feedback"
										}),
										/* @__PURE__ */ X("button", {
											type: "button",
											class: "btn btn-outline btn-sm",
											onClick: () => e.downloadFile && void e.downloadFile(de),
											children: "⬇️ Tải file DPO"
										}),
										/* @__PURE__ */ X("button", {
											type: "button",
											class: "btn btn-outline btn-sm",
											onClick: xe,
											children: t("rag.open_workspace")
										})
									]
								}),
								/* @__PURE__ */ X("div", {
									class: "console u-console-sm u-mt-sm",
									children: ue
								})
							] })
						]
					})]
				})
			})
		]
	});
}
// src/components/workspace/WorkspaceHelpers.ts
var Ze = {
	summary: {
		labelKey: "ws.schema.summary",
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
		labelKey: "ws.schema.contract",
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
		labelKey: "ws.schema.nd13",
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
}, Qe = {
	general: {
		labelKey: "ws.preset.general",
		prompt: "Bạn là trợ lý AI chuyên nghiệp, trả lời chính xác, rõ ràng và súc tích bằng Markdown."
	},
	coder: {
		labelKey: "ws.preset.coder",
		prompt: "Bạn là kỹ sư phần mềm cao cấp. Viết mã sạch, an toàn, có chú thích ngắn gọn và giải thích giải pháp rõ ràng."
	},
	reasoning: {
		labelKey: "ws.preset.reasoning",
		prompt: "Hãy suy luận từng bước thật chặt chẽ, kiểm chứng logic và trình bày kết luận rõ ràng."
	},
	translate: {
		labelKey: "ws.preset.translate",
		prompt: "Bạn là biên dịch viên chuyên nghiệp. Dịch tự nhiên, chuẩn thuật ngữ chuyên ngành và giữ nguyên ngữ cảnh."
	},
	summarize: {
		labelKey: "ws.preset.summarize",
		prompt: "Tóm tắt nội dung thành các gạch đầu dòng ngắn gọn, nổi bật các ý chính và con số quan trọng."
	},
	rag: {
		labelKey: "ws.preset.rag",
		prompt: "Trả lời trung thực dựa trên tài liệu nội bộ RAG được cung cấp và nêu rõ nguồn trích dẫn [1], [2].",
		enableRag: !0
	}
}, $e = [
	{
		id: "rag",
		titleKey: "ws.starter.rag.title",
		subKey: "ws.starter.rag.sub",
		enableRag: !0,
		prompt: "Tóm tắt những điểm quan trọng nhất trong kho tài liệu .vaidb hiện tại và kèm trích dẫn nguồn."
	},
	{
		id: "ft",
		titleKey: "ws.starter.ft.title",
		subKey: "ws.starter.ft.sub",
		prompt: "So sánh ưu nhược điểm giữa QLoRA, DoRA và Full Fine-Tuning cho mô hình tiếng Việt 7B."
	},
	{
		id: "nd13",
		titleKey: "ws.starter.nd13.title",
		subKey: "ws.starter.nd13.sub",
		prompt: "Đề xuất checklist bảo vệ dữ liệu cá nhân theo Nghị định 13/2023/NĐ-CP khi triển khai AI nội bộ."
	},
	{
		id: "models",
		titleKey: "ws.starter.models.title",
		subKey: "ws.starter.models.sub",
		openRunner: !0
	}
];
function et(e, t) {
	let n = String(e ?? "").trim();
	if (!n) return t;
	let r = Number(n);
	return Number.isFinite(r) ? r : t;
}
function tt(e) {
	try {
		let t = JSON.parse(e);
		return t && typeof t == "object" && !Array.isArray(t) ? {
			ok: !0,
			value: t
		} : {
			ok: !1,
			error: "JSON Schema phải là một JSON object hợp lệ."
		};
	} catch (e) {
		return {
			ok: !1,
			error: `JSON Schema lỗi cú pháp: ${e instanceof Error ? e.message : String(e)}`
		};
	}
}
function nt(e) {
	return {
		message: e.message,
		history: e.history.slice(-12).map((e) => ({
			role: e.role,
			content: e.content
		})),
		chat_id: e.chatId || void 0,
		tenant_id: e.tenantId || void 0,
		enable_memgpt: e.enableMemgpt,
		enable_rag: e.enableRag,
		show_speed: !e.responseSchema,
		system_prompt: e.form.systemPrompt.trim(),
		temperature: et(e.form.temperature, .7),
		top_p: et(e.form.topP, .9),
		max_tokens: et(e.form.maxTokens, 1024),
		repetition_penalty: et(e.form.repPenalty, 1.1),
		images: e.images,
		response_schema: e.responseSchema,
		response_schema_name: e.responseSchemaName
	};
}
function rt(e) {
	return {
		message: e.message,
		tenant_id: e.tenantId || null,
		max_steps: e.maxSteps ?? 4,
		images: e.images,
		response_schema: e.responseSchema,
		response_schema_name: e.responseSchemaName
	};
}
function it(e, t) {
	let n = Math.max(.05, t / 1e3);
	return `⚡ ${(Math.max(1, Math.round(e.split(/\s+/).filter(Boolean).length * 1.3)) / n).toFixed(1)} tok/s • ${n.toFixed(1)}s`;
}
async function at(e, t, n) {
	let r = Array.from(e).filter((e) => e.type.startsWith("image/"));
	if (!r.length) return n("Vui lòng chọn tệp ảnh PNG, JPEG, WEBP hoặc GIF.", "warn"), [];
	let i = Math.max(0, 4 - t);
	if (i <= 0) return n("Tối đa 4 ảnh Vision mỗi lượt gửi.", "warn"), [];
	let a = [];
	for (let e of r.slice(0, i)) {
		if (e.size > 8388608) {
			n(`Ảnh '${e.name}' vượt quá 8 MB.`, "warn");
			continue;
		}
		let t = await new Promise((t, n) => {
			let r = new FileReader();
			r.onload = () => t(String(r.result || "")), r.onerror = () => n(/* @__PURE__ */ Error("Không thể đọc tệp ảnh.")), r.readAsDataURL(e);
		});
		a.push({
			name: e.name,
			mime_type: e.type || "image/png",
			data_url: t,
			size_bytes: e.size
		});
	}
	return a;
}
function ot(e, t, n) {
	if (t === "tool_call") e.tools.push({
		tool: String(n.name || "tool"),
		name: String(n.name || "tool"),
		arguments: n.arguments || {},
		status: "running"
	});
	else if (t === "tool_result") {
		let t = e.tools.findIndex((e) => e.name === String(n.name || "") && e.status === "running"), r = typeof n.approval_id == "string" ? n.approval_id : void 0;
		t >= 0 ? e.tools[t] = {
			...e.tools[t],
			status: String(n.status || "ok"),
			approval_id: r
		} : e.tools.push({
			tool: String(n.name || "tool"),
			status: String(n.status || "ok"),
			approval_id: r
		});
	} else if (t === "hitl_pending") {
		let t = String(n.approval_id || "");
		t && !e.pending.includes(t) && e.pending.push(t);
	} else if (t === "token") n.delta === void 0 ? n.text !== void 0 && (e.answer = String(n.text)) : e.answer += String(n.delta);
	else if (t === "done") typeof n.answer == "string" && (e.answer = n.answer), Array.isArray(n.pending_approvals) && (e.pending = n.pending_approvals.map(String)), typeof n.structured_valid == "boolean" && (e.structValid = n.structured_valid), Array.isArray(n.schema_errors) && (e.schemaErrors = n.schema_errors.map(String));
	else if (t === "error") throw Error(String(n.error || "MCP Stream Error"));
	return {
		role: "assistant",
		content: e.answer || "🔧 Đang thực thi công cụ MCP...",
		tool_calls: [...e.tools],
		pending_approvals: [...e.pending],
		structured_valid: e.structValid,
		schema_errors: [...e.schemaErrors]
	};
}
// src/components/workspace/ChatComposer.tsx
function st({ t: e, draft: t, onDraftChange: n, streaming: r, uploadingDoc: i, enableRag: a, ragChunkCount: o, enableMemgpt: s, enableMcpTools: c, isEnterprise: l, tenants: u, selectedTenantId: d, visionImages: f, schemaConfig: p, fileInputRef: m, visionInputRef: h, onAttachFiles: g, onAttachVisionImages: _, onRemoveVisionImage: v, onToggleSchema: y, onSelectSchemaPreset: b, onSchemaTextChange: x, onToggleRag: S, onToggleMemgpt: C, onToggleMcp: w, onSelectTenant: T, onSend: E, onStop: D }) {
	return /* @__PURE__ */ X("div", {
		class: "uw-composer",
		children: [
			/* @__PURE__ */ X("div", {
				class: "uw-composer-bar",
				children: [
					/* @__PURE__ */ X("input", {
						ref: m,
						type: "file",
						class: "u-sr-file",
						multiple: !0,
						accept: ".pdf,.docx,.xlsx,.pptx,.csv,.tsv,.txt,.md,.json,.jsonl,.png,.jpg,.jpeg,.webp",
						onChange: (e) => {
							let t = e.currentTarget.files;
							t && t.length && g(t);
						}
					}),
					/* @__PURE__ */ X("button", {
						type: "button",
						class: "uw-tool-pill",
						id: "btn-uw-attach",
						disabled: i,
						onClick: () => m.current?.click(),
						children: e(i ? "ws.uploading" : "ws.attach_doc")
					}),
					/* @__PURE__ */ X("input", {
						ref: h,
						type: "file",
						class: "u-sr-file",
						multiple: !0,
						accept: "image/png,image/jpeg,image/webp,image/gif",
						onChange: (e) => {
							let t = e.currentTarget.files;
							t && t.length && _(t);
						}
					}),
					/* @__PURE__ */ X("button", {
						type: "button",
						class: `uw-tool-pill${f.length > 0 ? " active" : ""}`,
						id: "btn-uw-vision",
						onClick: () => h.current?.click(),
						children: [e("ws.attach_vision"), f.length > 0 && /* @__PURE__ */ X("span", {
							class: "uw-pill-count",
							children: f.length
						})]
					}),
					/* @__PURE__ */ X("button", {
						type: "button",
						class: `uw-tool-pill${p.enabled ? " active" : ""}`,
						id: "uw-toggle-schema",
						"aria-pressed": p.enabled ? "true" : "false",
						onClick: y,
						children: e("ws.schema_toggle")
					}),
					/* @__PURE__ */ X("button", {
						type: "button",
						class: `uw-tool-pill${a ? " active" : ""}`,
						id: "uw-toggle-rag",
						"aria-pressed": a ? "true" : "false",
						onClick: S,
						children: [e("ws.rag_toggle"), o > 0 && /* @__PURE__ */ X("span", {
							class: "uw-pill-count",
							children: o
						})]
					}),
					/* @__PURE__ */ X("button", {
						type: "button",
						class: `uw-tool-pill${s ? " active" : ""}`,
						id: "uw-toggle-memgpt",
						"aria-pressed": s ? "true" : "false",
						onClick: C,
						children: e("ws.memgpt_toggle")
					}),
					l && /* @__PURE__ */ X("button", {
						type: "button",
						class: `uw-tool-pill${c ? " active" : ""}`,
						id: "uw-toggle-mcp",
						"aria-pressed": c ? "true" : "false",
						onClick: w,
						children: e("ws.mcp_toggle")
					}),
					l && u.length > 0 && /* @__PURE__ */ X("select", {
						class: "uw-tenant-select",
						"aria-label": "Tenant RAG",
						value: d,
						onChange: (e) => T(e.currentTarget.value),
						children: [/* @__PURE__ */ X("option", {
							value: "",
							children: e("ws.tenant.global")
						}), u.map((e) => /* @__PURE__ */ X("option", {
							value: e.tenant_id,
							children: ["🏢 ", e.name || e.tenant_id]
						}, e.tenant_id))]
					})
				]
			}),
			f.length > 0 && /* @__PURE__ */ X("div", {
				class: "uw-vision-strip",
				id: "uw-vision-strip",
				children: f.map((t, n) => /* @__PURE__ */ X("div", {
					class: "uw-vision-chip",
					children: [
						/* @__PURE__ */ X("img", {
							src: t.data_url,
							alt: t.name,
							class: "uw-vision-thumb"
						}),
						/* @__PURE__ */ X("span", { children: t.name }),
						/* @__PURE__ */ X("button", {
							type: "button",
							class: "btn-del-chat-sess",
							"aria-label": e("ws.delete"),
							onClick: () => v(n),
							children: "✕"
						})
					]
				}, n))
			}),
			p.enabled && /* @__PURE__ */ X("div", {
				class: "uw-schema-panel",
				id: "uw-schema-panel",
				children: [/* @__PURE__ */ X("div", {
					class: "uw-schema-head",
					children: [/* @__PURE__ */ X("strong", { children: [
						e("ws.schema.heading"),
						" (",
						p.name,
						")"
					] }), /* @__PURE__ */ X("div", {
						class: "uw-schema-presets",
						children: Object.entries(Ze).map(([t, n]) => /* @__PURE__ */ X("button", {
							type: "button",
							class: "pg-chip",
							onClick: () => b(n.name, n.schema),
							children: e(n.labelKey)
						}, t))
					})]
				}), /* @__PURE__ */ X("textarea", {
					id: "uw-schema-input",
					class: "uw-schema-textarea",
					rows: 4,
					value: p.text,
					onInput: (e) => x(e.currentTarget.value)
				})]
			}),
			/* @__PURE__ */ X("div", {
				class: "uw-input-row",
				children: [/* @__PURE__ */ X("textarea", {
					id: "uw-input",
					rows: 2,
					placeholder: e("ws.composer_placeholder"),
					value: t,
					onInput: (e) => n(e.currentTarget.value),
					onPaste: (e) => {
						let t = e.clipboardData?.items;
						if (!t) return;
						let n = [];
						for (let e = 0; e < t.length; e += 1) if (t[e].type.startsWith("image/")) {
							let r = t[e].getAsFile();
							r && n.push(r);
						}
						n.length > 0 && (e.preventDefault(), _(n));
					},
					onKeyDown: (e) => {
						e.key === "Enter" && !e.shiftKey && (e.preventDefault(), E());
					}
				}), r ? /* @__PURE__ */ X("button", {
					type: "button",
					class: "btn btn-danger uw-send-btn",
					id: "btn-uw-stop",
					onClick: D,
					children: e("ws.stop")
				}) : /* @__PURE__ */ X("button", {
					type: "button",
					class: "btn btn-ok uw-send-btn",
					id: "btn-uw-send",
					onClick: E,
					children: e("ws.send")
				})]
			})
		]
	});
}
// src/components/workspace/ChatTranscript.tsx
function ct({ t: e, messages: t, editingIdx: n, correctionText: r, rateButtonClass: i = "btn-ch-rate", feedEndRef: a, onSelectStarter: o, onRateMessage: s, onToggleEditDpo: c, onCorrectionTextChange: l, onSaveCorrection: u, onCancelEditDpo: d, onOpenHitlQueue: f }) {
	return /* @__PURE__ */ X("div", {
		class: "chat-box uw-feed",
		id: "uw-chat-box",
		"data-no-i18n": "1",
		children: [t.length === 0 ? /* @__PURE__ */ X("div", {
			class: "uw-welcome",
			children: [
				/* @__PURE__ */ X("div", {
					class: "uw-welcome-badge",
					children: "✨ EvoNet-Studio v3.0"
				}),
				/* @__PURE__ */ X("h3", { children: e("ws.welcome_title") }),
				/* @__PURE__ */ X("p", {
					class: "subtitle",
					children: e("ws.welcome_sub")
				}),
				/* @__PURE__ */ X("div", {
					class: "uw-starters",
					children: $e.map((t) => /* @__PURE__ */ X("button", {
						type: "button",
						class: "uw-starter-card",
						onClick: () => o(t),
						children: [/* @__PURE__ */ X("strong", { children: e(t.titleKey) }), /* @__PURE__ */ X("span", { children: e(t.subKey) })]
					}, t.id))
				})
			]
		}) : t.map((t, a) => t.role === "user" ? /* @__PURE__ */ X("div", {
			class: "msg msg-user uw-msg-user",
			children: [t.images && t.images.length > 0 && /* @__PURE__ */ X("div", {
				class: "uw-vision-msg-thumbs",
				children: t.images.map((e, t) => /* @__PURE__ */ X("img", {
					src: e.data_url,
					alt: e.name,
					class: "uw-vision-msg-img"
				}, t))
			}), /* @__PURE__ */ X("div", { children: t.content })]
		}, a) : /* @__PURE__ */ X("div", {
			class: "msg msg-bot uw-msg-bot",
			children: [
				t.content ? /* @__PURE__ */ X(Je, {
					text: t.content,
					thinkingLabel: e("rag.thinking")
				}) : /* @__PURE__ */ X("div", {
					class: "subtitle",
					children: e("ws.thinking_status")
				}),
				t.tool_calls && t.tool_calls.length > 0 && /* @__PURE__ */ X("div", {
					class: "u-badge-row u-mt-sm",
					children: t.tool_calls.map((e, t) => /* @__PURE__ */ X($, {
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
				t.pending_approvals && t.pending_approvals.length > 0 && /* @__PURE__ */ X("div", {
					class: "uw-hitl-alert",
					children: [/* @__PURE__ */ X("span", { children: [
						e("ws.hitl.waiting"),
						" ",
						t.pending_approvals.join(", ")
					] }), /* @__PURE__ */ X("button", {
						type: "button",
						class: "btn btn-sm btn-ok",
						onClick: f,
						children: e("ws.hitl.open_queue")
					})]
				}),
				/* @__PURE__ */ X(Ye, {
					citations: t.citations,
					headerLabel: e("rag.citations_header")
				}),
				/* @__PURE__ */ X("div", {
					class: "msg-actions uw-msg-actions",
					children: [
						/* @__PURE__ */ X("button", {
							type: "button",
							class: "btn btn-sm btn-outline",
							onClick: () => void Ue(t.content, "AI"),
							children: e("ws.copy")
						}),
						/* @__PURE__ */ X("button", {
							type: "button",
							class: `btn btn-sm btn-outline ${i}${t.rating === "up" ? " is-rated-ok" : ""}`,
							onClick: () => s(a, "up"),
							children: e("ws.rate_up")
						}),
						/* @__PURE__ */ X("button", {
							type: "button",
							class: `btn btn-sm btn-outline ${i}${t.rating === "down" ? " is-rated-bad" : ""}`,
							onClick: () => c(a),
							children: e("ws.rate_down")
						}),
						t.structured_valid === !0 && /* @__PURE__ */ X($, {
							tone: "ok",
							compact: !0,
							children: e("ws.schema.valid")
						}),
						t.structured_valid === !1 && /* @__PURE__ */ X($, {
							tone: "warn",
							compact: !0,
							children: [
								"⚠️ Schema (",
								(t.schema_errors || []).length,
								" ",
								e("ws.schema.errors"),
								")"
							]
						}),
						t.dlp_action && t.dlp_action !== "allow" && /* @__PURE__ */ X($, {
							tone: "warn",
							compact: !0,
							children: ["🛡️ DLP: ", t.dlp_action.toUpperCase()]
						}),
						t.trace_id && /* @__PURE__ */ X($, {
							tone: "info",
							compact: !0,
							children: ["🔎 ", t.trace_id.slice(0, 12)]
						}),
						t.speed_label && /* @__PURE__ */ X("span", {
							class: "subtitle uw-speed-meta",
							children: t.speed_label
						})
					]
				}),
				n === a && /* @__PURE__ */ X("div", {
					class: "uw-dpo-box",
					children: [/* @__PURE__ */ X("textarea", {
						rows: 2,
						placeholder: e("ws.dpo.placeholder"),
						value: r,
						onInput: (e) => l(e.currentTarget.value)
					}), /* @__PURE__ */ X("div", {
						class: "btn-row",
						children: [/* @__PURE__ */ X("button", {
							type: "button",
							class: "btn btn-sm btn-ok",
							onClick: () => u(a),
							children: e("ws.save_dpo")
						}), /* @__PURE__ */ X("button", {
							type: "button",
							class: "btn btn-sm btn-outline",
							onClick: d,
							children: "✕"
						})]
					})]
				})
			]
		}, a)), /* @__PURE__ */ X("div", { ref: a })]
	});
}
// src/components/workspace/ModelSettingsDrawer.tsx
function lt({ t: e, open: t, activePreset: n, form: r, connecting: i, onClose: a, onSelectPreset: o, onUpdateForm: s, onConnect: c, onOpenModelRunner: l }) {
	let u = q(null);
	return me(() => {
		if (!t) return;
		let e = document.activeElement;
		u.current?.focus();
		let n = (e) => {
			e.key === "Escape" && (e.preventDefault(), a());
		};
		return document.addEventListener("keydown", n), () => {
			if (document.removeEventListener("keydown", n), e && typeof e.focus == "function" && e.isConnected) try {
				e.focus();
			} catch {}
		};
	}, [t, a]), t ? /* @__PURE__ */ X("div", {
		class: "uw-drawer-backdrop",
		onClick: a,
		children: /* @__PURE__ */ X("aside", {
			class: "uw-drawer card",
			role: "dialog",
			"aria-modal": "true",
			"aria-label": e("ws.drawer_title"),
			onClick: (e) => e.stopPropagation(),
			children: [
				/* @__PURE__ */ X("div", {
					class: "u-card-head",
					children: [/* @__PURE__ */ X("h3", { children: e("ws.drawer_title") }), /* @__PURE__ */ X("button", {
						ref: u,
						type: "button",
						class: "btn btn-sm btn-outline",
						onClick: a,
						children: "✕"
					})]
				}),
				/* @__PURE__ */ X("div", {
					class: "pg-filter-chips u-mb-md",
					children: Object.entries(Qe).map(([t, r]) => /* @__PURE__ */ X("button", {
						type: "button",
						class: `pg-chip${n === t ? " active" : ""}`,
						onClick: () => o(t, r.prompt, r.enableRag),
						children: e(r.labelKey)
					}, t))
				}),
				/* @__PURE__ */ X("div", {
					class: "field",
					children: [/* @__PURE__ */ X("label", {
						for: "uw-backend",
						children: e("ws.drawer.backend")
					}), /* @__PURE__ */ X("select", {
						id: "uw-backend",
						value: r.backend,
						onChange: (e) => s({ backend: e.currentTarget.value }),
						children: [
							/* @__PURE__ */ X("option", {
								value: "edge",
								children: "vietnamese-ai Edge Zero-GPU"
							}),
							/* @__PURE__ */ X("option", {
								value: "ollama",
								children: "Local Ollama (Stream)"
							}),
							/* @__PURE__ */ X("option", {
								value: "vllm",
								children: "Local vLLM (OpenAI Stream)"
							}),
							/* @__PURE__ */ X("option", {
								value: "gemini",
								children: "Google Gemini (Stream)"
							}),
							/* @__PURE__ */ X("option", {
								value: "openai",
								children: "OpenAI (Stream)"
							}),
							/* @__PURE__ */ X("option", {
								value: "transformers",
								children: "HuggingFace Transformers + LoRA"
							})
						]
					})]
				}),
				/* @__PURE__ */ X("div", {
					class: "field",
					children: [/* @__PURE__ */ X("label", {
						for: "uw-model",
						children: e("ws.drawer.model_path")
					}), /* @__PURE__ */ X("input", {
						type: "text",
						id: "uw-model",
						value: r.modelPath,
						onInput: (e) => s({ modelPath: e.currentTarget.value })
					})]
				}),
				/* @__PURE__ */ X("div", {
					class: "form-row",
					children: [/* @__PURE__ */ X("div", { children: [/* @__PURE__ */ X("label", {
						for: "uw-baseurl",
						children: e("ws.drawer.base_url")
					}), /* @__PURE__ */ X("input", {
						type: "text",
						id: "uw-baseurl",
						placeholder: "http://127.0.0.1:11434",
						value: r.baseUrl,
						onInput: (e) => s({ baseUrl: e.currentTarget.value })
					})] }), /* @__PURE__ */ X("div", { children: [/* @__PURE__ */ X("label", {
						for: "uw-apikey",
						children: e("ws.drawer.api_key")
					}), /* @__PURE__ */ X("input", {
						type: "password",
						id: "uw-apikey",
						placeholder: e("ws.drawer.api_key_placeholder"),
						value: r.apiKey,
						onInput: (e) => s({ apiKey: e.currentTarget.value })
					})] })]
				}),
				/* @__PURE__ */ X("div", {
					class: "field",
					children: [/* @__PURE__ */ X("label", {
						for: "uw-sysprompt",
						children: e("ws.drawer.system_prompt")
					}), /* @__PURE__ */ X("textarea", {
						id: "uw-sysprompt",
						rows: 3,
						value: r.systemPrompt,
						onInput: (e) => s({ systemPrompt: e.currentTarget.value })
					})]
				}),
				/* @__PURE__ */ X("div", {
					class: "form-row",
					children: [
						/* @__PURE__ */ X("div", { children: [/* @__PURE__ */ X("label", {
							for: "uw-temp",
							children: "Temperature"
						}), /* @__PURE__ */ X("input", {
							type: "number",
							id: "uw-temp",
							min: 0,
							max: 2,
							step: .1,
							value: r.temperature,
							onInput: (e) => s({ temperature: e.currentTarget.value })
						})] }),
						/* @__PURE__ */ X("div", { children: [/* @__PURE__ */ X("label", {
							for: "uw-topp",
							children: "Top-P"
						}), /* @__PURE__ */ X("input", {
							type: "number",
							id: "uw-topp",
							min: .05,
							max: 1,
							step: .05,
							value: r.topP,
							onInput: (e) => s({ topP: e.currentTarget.value })
						})] }),
						/* @__PURE__ */ X("div", { children: [/* @__PURE__ */ X("label", {
							for: "uw-maxtok",
							children: "Max Tokens"
						}), /* @__PURE__ */ X("input", {
							type: "number",
							id: "uw-maxtok",
							min: 32,
							max: 8192,
							step: 64,
							value: r.maxTokens,
							onInput: (e) => s({ maxTokens: e.currentTarget.value })
						})] }),
						/* @__PURE__ */ X("div", { children: [/* @__PURE__ */ X("label", {
							for: "uw-rep",
							children: "Rep. Penalty"
						}), /* @__PURE__ */ X("input", {
							type: "number",
							id: "uw-rep",
							min: 1,
							max: 2,
							step: .05,
							value: r.repPenalty,
							onInput: (e) => s({ repPenalty: e.currentTarget.value })
						})] })
					]
				}),
				/* @__PURE__ */ X("div", {
					class: "btn-row",
					children: [/* @__PURE__ */ X("button", {
						type: "button",
						class: "btn btn-ok",
						id: "btn-uw-connect",
						disabled: i,
						onClick: c,
						children: i ? "⏳..." : e("ws.connect_save")
					}), /* @__PURE__ */ X("button", {
						type: "button",
						class: "btn btn-outline",
						onClick: l,
						children: e("ws.drawer.hf_lab")
					})]
				})
			]
		})
	}) : null;
}
// src/components/workspace/useWorkspaceSessions.ts
function ut({ selectedTenantId: e, systemPrompt: t, notify: n, downloadFile: r, onReplaceMessages: i, onSyncSessionMeta: a, onResetDpoEdit: o }) {
	let [s, c] = G("chat"), [l, u] = G(""), [d, f] = G([]), [p, m] = G(""), [h, g] = G([]), [_, v] = G("mac_dinh"), [y, b] = G([]), [x, S] = G(""), [C, w] = G(""), [T, E] = G("outputs/workspace_dpo_dataset.jsonl"), D = J(async () => {
		try {
			let e = await Z("/api/chat/sessions");
			f(e.sessions || []);
		} catch {}
	}, []), O = J(async () => {
		try {
			let e = (await Z("/api/workspaces")).workspaces || [];
			g(e);
			let t = e.find((e) => (e.ma_workspace || e.id) === _)?.ma_workspace || e[0]?.ma_workspace || e[0]?.id || "mac_dinh";
			v(t);
			let n = await Z(`/api/workspaces/sessions?workspace_id=${encodeURIComponent(t)}`);
			b(n.sessions || []);
		} catch {}
	}, [_]), ee = J(async (e) => {
		try {
			let t = (await Z(`/api/chat/sessions/${encodeURIComponent(e)}`)).session;
			if (!t) return;
			c("chat"), m(e), i(t.messages || []), a({
				systemPrompt: t.system_prompt,
				tenantId: t.tenant_id === void 0 ? void 0 : t.tenant_id || ""
			}), o();
		} catch (e) {
			n(e instanceof Error ? e.message : String(e), "error");
		}
	}, [
		n,
		i,
		o,
		a
	]), k = J(async () => {
		try {
			let r = await Q("/api/chat/sessions", {
				title: "Cuộc trò chuyện mới",
				system_prompt: t.trim(),
				tenant_id: e
			});
			c("chat"), m(r.session?.chat_id || ""), i([]), o(), await D(), n("Đã tạo cuộc trò chuyện mới!", "ok");
		} catch (e) {
			n(e instanceof Error ? e.message : String(e), "error");
		}
	}, [
		D,
		n,
		i,
		o,
		e,
		t
	]), A = J(async (e) => {
		try {
			await Re(`/api/chat/sessions/${encodeURIComponent(e)}`), p === e && (m(""), i([])), await D();
		} catch (e) {
			n(e instanceof Error ? e.message : String(e), "error");
		}
	}, [
		p,
		D,
		n,
		i
	]), j = J(async (e) => {
		if (S(e), !e) i([]);
		else try {
			i(((await Z(`/api/workspaces/messages?session_id=${encodeURIComponent(e)}`)).messages || []).map((e) => ({
				role: e.vai_tro === "user" || e.role === "user" ? "user" : "assistant",
				content: e.noi_dung || e.content || "",
				rating: e.danh_gia || e.rating || "",
				workspace_msg_id: e.id || e.id_tin_nhan
			}))), o();
		} catch (e) {
			n(e instanceof Error ? e.message : String(e), "error");
		}
	}, [
		n,
		i,
		o
	]), M = J(async (e) => {
		v(e);
		try {
			let t = (await Z(`/api/workspaces/sessions?workspace_id=${encodeURIComponent(e)}`)).sessions || [];
			b(t), await j(t[0]?.ma_phien || t[0]?.id || "");
		} catch (e) {
			n(e instanceof Error ? e.message : String(e), "error");
		}
	}, [j, n]), N = J(async () => {
		let e = C.trim();
		if (e) try {
			await Q("/api/workspaces", { name: e }), w(""), n(`Đã tạo workspace '${e}'`, "ok"), await O();
		} catch (e) {
			n(e instanceof Error ? e.message : String(e), "error");
		}
	}, [
		O,
		C,
		n
	]), P = J(async () => {
		try {
			let e = await Q("/api/workspaces/sessions", {
				workspace_id: _ || "mac_dinh",
				title: `Phiên ${(/* @__PURE__ */ new Date()).toLocaleTimeString()}`
			}), t = e.ma_phien || e.id || "";
			await M(_ || "mac_dinh"), t && await j(t), n("Đã tạo phiên Workspace SQLite mới!", "ok");
		} catch (e) {
			n(e instanceof Error ? e.message : String(e), "error");
		}
	}, [
		_,
		j,
		n,
		M
	]), F = J(async () => {
		try {
			let e = await Q("/api/workspaces/export-dpo", { workspace_id: _ || null });
			e.duong_dan && E(e.duong_dan), n("Đã xuất DPO dataset từ Workspace!", "ok"), r && e.duong_dan && r(e.duong_dan);
		} catch (e) {
			n(e instanceof Error ? e.message : String(e), "error");
		}
	}, [
		_,
		r,
		n
	]);
	return {
		railMode: s,
		setRailMode: c,
		sessionFilter: l,
		setSessionFilter: u,
		filteredSessions: he(() => {
			let e = l.trim().toLowerCase();
			return e ? d.filter((t) => t.title.toLowerCase().includes(e)) : d;
		}, [d, l]),
		activeChatId: p,
		setActiveChatId: m,
		workspaces: h,
		activeWorkspaceId: _,
		wsSessions: y,
		activeWsSessionId: x,
		setActiveWsSessionId: S,
		newWsName: C,
		setNewWsName: w,
		lastDpoPath: T,
		loadChatSessions: D,
		loadWorkspaces: O,
		openChatSession: ee,
		createNewChat: k,
		deleteChatSession: A,
		loadWorkspaceMessages: j,
		selectWorkspace: M,
		createWorkspace: N,
		createWsSession: P,
		exportWorkspaceDpo: F
	};
}
// src/components/workspace/WorkspaceHeader.tsx
function dt({ t: e, loadedModel: t, ragDocCount: n, ragChunkCount: r, ragIsDense: i, promptsOpen: a, promptTemplates: o, onToggleRail: s, onOpenSettings: c, onToggleSettings: l, onTogglePrompts: u, onClosePrompts: d, onApplyPromptTemplate: f, onClearChat: p }) {
	return /* @__PURE__ */ X("header", {
		class: "uw-header",
		children: [/* @__PURE__ */ X("div", {
			class: "uw-header-left",
			children: [
				/* @__PURE__ */ X("button", {
					type: "button",
					class: "btn btn-sm btn-outline",
					title: e("ws.toggle_rail"),
					"aria-label": e("ws.toggle_rail"),
					onClick: s,
					children: "☰"
				}),
				/* @__PURE__ */ X("button", {
					type: "button",
					class: "uw-model-pill",
					id: "btn-uw-model-pill",
					onClick: c,
					children: [
						/* @__PURE__ */ X("span", {
							class: "uw-dot-ok",
							"aria-hidden": "true"
						}),
						/* @__PURE__ */ X("strong", { children: t.model || "micro-core-edge" }),
						/* @__PURE__ */ X("span", {
							class: "uw-pill-sub",
							children: [
								"(",
								t.backend || "edge",
								")"
							]
						}),
						t.lora_path && /* @__PURE__ */ X($, {
							tone: "accent",
							compact: !0,
							children: "🧩 LoRA"
						})
					]
				}),
				r > 0 && /* @__PURE__ */ X($, {
					tone: i ? "ok" : "info",
					compact: !0,
					children: [
						"📚 ",
						n,
						" docs • ",
						r,
						" chunks"
					]
				})
			]
		}), /* @__PURE__ */ X("div", {
			class: "uw-header-right",
			children: [
				/* @__PURE__ */ X("div", {
					class: "uw-popover-wrap",
					children: [/* @__PURE__ */ X("button", {
						type: "button",
						class: "btn btn-sm btn-outline",
						id: "btn-uw-prompts",
						onClick: u,
						children: e("ws.prompt_lib")
					}), a && /* @__PURE__ */ X("div", {
						class: "uw-popover card",
						children: [/* @__PURE__ */ X("div", {
							class: "u-card-head",
							children: [/* @__PURE__ */ X("strong", { children: e("ws.prompts.heading") }), /* @__PURE__ */ X("button", {
								type: "button",
								class: "btn btn-sm btn-outline",
								onClick: d,
								children: "✕"
							})]
						}), o.length === 0 ? /* @__PURE__ */ X("div", {
							class: "subtitle",
							children: e("ws.prompts.empty")
						}) : /* @__PURE__ */ X("div", {
							class: "uw-prompt-list",
							children: o.slice(0, 8).map((t) => /* @__PURE__ */ X("button", {
								type: "button",
								class: "uw-prompt-item",
								onClick: () => f(t),
								children: [/* @__PURE__ */ X("strong", { children: t.title }), /* @__PURE__ */ X("span", {
									class: "subtitle",
									children: t.department || e("ws.prompts.default_dept")
								})]
							}, t.id))
						})]
					})]
				}),
				/* @__PURE__ */ X("button", {
					type: "button",
					class: "btn btn-sm btn-outline",
					id: "btn-uw-settings",
					onClick: l,
					children: e("ws.model_settings")
				}),
				/* @__PURE__ */ X("button", {
					type: "button",
					class: "btn btn-sm btn-outline",
					id: "btn-uw-clear",
					onClick: p,
					children: e("ws.clear")
				})
			]
		})]
	});
}
// src/components/workspace/WorkspaceSidebar.tsx
function ft({ t: e, railMode: t, onSwitchMode: n, sessionFilter: r, onSessionFilterChange: i, filteredSessions: a, activeChatId: o, onCreateNewChat: s, onOpenChatSession: c, onDeleteChatSession: l, workspaces: u, activeWorkspaceId: d, onSelectWorkspace: f, newWsName: p, onNewWsNameChange: m, onCreateWorkspace: h, wsSessions: g, activeWsSessionId: _, onCreateWsSession: v, onLoadWsMessages: y, onExportWorkspaceDpo: b, onDownloadDpo: x }) {
	return /* @__PURE__ */ X("aside", {
		class: "uw-rail card",
		"aria-label": "Chat history and workspaces",
		children: [/* @__PURE__ */ X("div", {
			class: "uw-rail-mode",
			role: "group",
			children: [/* @__PURE__ */ X("button", {
				type: "button",
				class: `uw-mode-pill${t === "chat" ? " active" : ""}`,
				id: "btn-uw-mode-chat",
				onClick: () => n("chat"),
				children: e("ws.mode.chat")
			}), /* @__PURE__ */ X("button", {
				type: "button",
				class: `uw-mode-pill${t === "workspace" ? " active" : ""}`,
				id: "btn-uw-mode-ws",
				onClick: () => n("workspace"),
				children: e("ws.mode.dpo")
			})]
		}), t === "chat" ? /* @__PURE__ */ X(S, { children: [
			/* @__PURE__ */ X("button", {
				type: "button",
				class: "btn btn-ok btn-sm uw-full-btn",
				id: "btn-uw-new-chat",
				onClick: s,
				children: e("ws.new_chat")
			}),
			/* @__PURE__ */ X("input", {
				type: "search",
				class: "uw-rail-search",
				placeholder: e("ws.search_sessions"),
				value: r,
				onInput: (e) => i(e.currentTarget.value)
			}),
			/* @__PURE__ */ X("div", {
				class: "uw-sess-list",
				children: a.length === 0 ? /* @__PURE__ */ X("div", {
					class: "subtitle uw-empty-rail",
					children: e("ws.empty_sessions")
				}) : a.map((t) => /* @__PURE__ */ X("div", {
					class: `chat-sess-item${t.chat_id === o ? " active" : ""}`,
					onClick: () => c(t.chat_id),
					children: [/* @__PURE__ */ X("div", {
						class: "chat-sess-title",
						title: t.title,
						children: t.title
					}), /* @__PURE__ */ X("div", {
						class: "uw-sess-meta",
						children: [/* @__PURE__ */ X("span", {
							class: "subtitle",
							children: t.message_count ?? 0
						}), /* @__PURE__ */ X("button", {
							type: "button",
							class: "btn-del-chat-sess",
							title: e("ws.delete"),
							"aria-label": e("ws.delete"),
							onClick: (e) => {
								e.stopPropagation(), l(t.chat_id);
							},
							children: "✕"
						})]
					})]
				}, t.chat_id))
			})
		] }) : /* @__PURE__ */ X("div", {
			class: "uw-ws-pane",
			children: [
				/* @__PURE__ */ X("div", {
					class: "uw-ws-create",
					children: [/* @__PURE__ */ X("input", {
						type: "text",
						placeholder: e("ws.new_ws_placeholder"),
						value: p,
						onInput: (e) => m(e.currentTarget.value)
					}), /* @__PURE__ */ X("button", {
						type: "button",
						class: "btn btn-ok btn-sm",
						onClick: h,
						children: "➕"
					})]
				}),
				/* @__PURE__ */ X("label", {
					for: "uw-ws-select",
					children: "Workspace (SQLite)"
				}),
				/* @__PURE__ */ X("select", {
					id: "uw-ws-select",
					value: d,
					onChange: (e) => f(e.currentTarget.value),
					children: u.map((e) => {
						let t = e.ma_workspace || e.id || "mac_dinh";
						return /* @__PURE__ */ X("option", {
							value: t,
							children: e.ten || e.name || t
						}, t);
					})
				}),
				/* @__PURE__ */ X("div", {
					class: "uw-ws-btns",
					children: [/* @__PURE__ */ X("button", {
						type: "button",
						class: "btn btn-ok btn-sm",
						onClick: v,
						children: e("ws.new_session")
					}), /* @__PURE__ */ X("button", {
						type: "button",
						class: "btn btn-outline btn-sm",
						onClick: b,
						children: e("ws.export_dpo")
					})]
				}),
				/* @__PURE__ */ X("div", {
					class: "uw-sess-list",
					children: g.length === 0 ? /* @__PURE__ */ X("div", {
						class: "subtitle uw-empty-rail",
						children: e("ws.empty_sessions")
					}) : g.map((e) => {
						let t = e.ma_phien || e.id || "";
						return /* @__PURE__ */ X("div", {
							class: `chat-sess-item${t === _ ? " active" : ""}`,
							onClick: () => y(t),
							children: /* @__PURE__ */ X("div", {
								class: "chat-sess-title",
								children: e.tieu_de || e.title || t
							})
						}, t);
					})
				}),
				x && /* @__PURE__ */ X("button", {
					type: "button",
					class: "btn btn-outline btn-sm uw-full-btn",
					onClick: x,
					children: e("ws.download_dpo")
				})
			]
		})]
	});
}
// src/components/workspace/workspaceStreams.ts
async function pt(e) {
	let t = {
		tools: [],
		answer: "",
		pending: [],
		structValid: null,
		schemaErrors: []
	};
	e.onUpdateMessages((t) => [
		...t,
		{
			role: "user",
			content: e.text,
			images: e.images.length ? e.images : void 0
		},
		{
			role: "assistant",
			content: "🔧 Đang khởi chạy vòng lặp Native ReAct MCP..."
		}
	]);
	try {
		await Ve("/api/enterprise/agents/tool-chat/stream", rt({
			message: e.text,
			tenantId: e.tenantId,
			images: e.images,
			responseSchema: e.activeSchema,
			responseSchemaName: e.schemaName
		}), (n, r) => {
			let i = ot(t, n, r);
			e.onUpdateMessages((e) => [...e.slice(0, -1), i]);
		}, e.signal);
	} catch (t) {
		if (!(t instanceof Error && t.name === "AbortError")) {
			let n = t instanceof Error ? t.message : String(t);
			e.onUpdateMessages((e) => [...e.slice(0, -1), {
				role: "assistant",
				content: `❌ ${n}`
			}]), e.notify(n, "error");
		}
	}
}
async function mt(e) {
	let t = e.chatId;
	if (!t) try {
		t = (await Q("/api/chat/sessions", {
			title: e.text.slice(0, 42),
			system_prompt: e.form.systemPrompt.trim(),
			tenant_id: e.tenantId
		})).session?.chat_id || "", e.onEnsureChatId(t);
	} catch {}
	e.onUpdateMessages((t) => [
		...t,
		{
			role: "user",
			content: e.text,
			images: e.images.length ? e.images : void 0
		},
		{
			role: "assistant",
			content: ""
		}
	]);
	let n = performance.now(), r = "", i = [], a = "", o = "", s = null, c = [], l = null;
	try {
		if (await Ve("/api/chat/stream", nt({
			message: e.text,
			history: e.history,
			chatId: t,
			tenantId: e.tenantId,
			enableMemgpt: e.enableMemgpt,
			enableRag: e.enableRag,
			form: e.form,
			images: e.images,
			responseSchema: e.activeSchema,
			responseSchemaName: e.schemaName
		}), (t, n) => {
			t === "token" ? (n.delta === void 0 ? n.text !== void 0 && (r = String(n.text)) : r += String(n.delta), e.onUpdateMessages((e) => e.length ? [...e.slice(0, -1), {
				...e[e.length - 1],
				content: r
			}] : e)) : t === "done" ? (n.text !== void 0 && (r = String(n.text)), Array.isArray(n.citations) && (i = n.citations), typeof n.trace_id == "string" && (a = n.trace_id), typeof n.dlp_action == "string" && (o = n.dlp_action), typeof n.structured_valid == "boolean" && (s = n.structured_valid), Array.isArray(n.schema_errors) && (c = n.schema_errors.map(String))) : t === "error" && (l = Error(String(n.error || n.detail || "Lỗi suy luận SSE")));
		}, e.signal), l) throw l;
		e.onUpdateMessages((t) => t.length ? [...t.slice(0, -1), {
			role: "assistant",
			content: r || "(Trống)",
			citations: i,
			trace_id: a || void 0,
			dlp_action: o || void 0,
			speed_label: it(r, performance.now() - n),
			model: e.loadedModelName,
			structured_valid: s,
			schema_errors: c
		}] : t), await e.onAfterDone();
	} catch (t) {
		if (t instanceof Error && t.name === "AbortError") e.onUpdateMessages((e) => [...e.slice(0, -1), {
			role: "assistant",
			content: r || "(Đã dừng bởi người dùng)",
			speed_label: "⏹ Đã dừng"
		}]);
		else {
			let n = t instanceof Error ? t.message : String(t);
			e.onUpdateMessages((e) => [...e.slice(0, -1), {
				role: "assistant",
				content: `❌ ${n}`
			}]), e.notify(n, "error");
		}
	}
}
// src/views/UnifiedWorkspaceView.tsx
function ht({ bridge: e = {} }) {
	let { t } = Ee(), n = typeof window < "u" && window.evoEdition === "Enterprise", [r, i] = G("unified-chat"), [a, o] = G(!0), s = q(null), c = q(!1), [l, u] = G([]), [d, f] = G(() => e.initialPrompt?.starter_message || ""), [p, m] = G(!1), [h, g] = G({
		idx: null,
		text: ""
	}), _ = q(null), v = q(null), [y, b] = G(() => !!e.initialEnableRag), [x, S] = G(!1), [C, w] = G(!1), [T, E] = G([]), [D, O] = G(""), [ee, k] = G(null), [A, j] = G(!1), [M, N] = G(!1), [P, F] = G([]), [te, ne] = G({
		enabled: !1,
		name: Ze.summary.name,
		text: Ze.summary.schema
	}), re = q(null), ie = q(null), [ae, I] = G(!1), [oe, L] = G(!1), [se, R] = G([]), [ce, le] = G("general"), [z, ue] = G({
		backend: "edge",
		model: "micro-core-edge"
	}), [B, de] = G(!1), [V, fe] = G(() => ({
		backend: "edge",
		modelPath: "micro-core-edge",
		baseUrl: "",
		apiKey: "",
		systemPrompt: e.initialPrompt?.system_prompt || Qe.general.prompt,
		temperature: "0.7",
		topP: "0.9",
		maxTokens: "1024",
		repPenalty: "1.1"
	})), H = J((e) => {
		fe((t) => ({
			...t,
			...e
		}));
	}, []), U = J((t, n = "info") => {
		e.toast ? e.toast(t, n) : He(t, n);
	}, [e]), W = J(() => g({
		idx: null,
		text: ""
	}), []), pe = J((e) => {
		e.systemPrompt && H({ systemPrompt: e.systemPrompt }), e.tenantId !== void 0 && O(e.tenantId);
	}, [H]), K = ut({
		selectedTenantId: D,
		systemPrompt: V.systemPrompt,
		notify: U,
		downloadFile: e.downloadFile,
		onReplaceMessages: u,
		onSyncSessionMeta: pe,
		onResetDpoEdit: W
	});
	me(() => () => {
		try {
			_.current?.abort();
		} catch {}
	}, []), me(() => {
		v.current?.scrollIntoView({
			behavior: "smooth",
			block: "end"
		});
	}, [l.length, p]), me(() => {
		r === "model-runner" && s.current && !c.current && e.renderModelRunnerLab && (c.current = !0, e.renderModelRunnerLab(s.current));
	}, [r, e]);
	let he = J(async () => {
		try {
			let e = await Z("/api/rag/stats");
			k(e);
		} catch {}
	}, []);
	me(() => {
		let t = !0;
		return (async () => {
			try {
				let [n, r] = await Promise.all([Z("/api/chat/config"), Z("/api/prompts").catch(() => ({ prompts: [] }))]);
				if (!t) return;
				let i = n.config || {}, a = n.loaded || {};
				ue({
					backend: a.backend && a.backend !== "none" ? a.backend : i.backend || "edge",
					model: a.model || i.model_path || "micro-core-edge",
					lora_path: a.lora_path || ""
				}), fe((t) => ({
					...t,
					backend: i.backend || t.backend,
					modelPath: i.model_path || t.modelPath,
					baseUrl: i.base_url || t.baseUrl,
					systemPrompt: i.system_prompt && !e.initialPrompt?.system_prompt ? i.system_prompt : t.systemPrompt,
					temperature: i.temperature === void 0 ? t.temperature : String(i.temperature),
					maxTokens: i.max_tokens === void 0 ? t.maxTokens : String(i.max_tokens)
				})), R(r.prompts || []);
			} catch {}
			if (t && (await Promise.all([
				K.loadChatSessions(),
				K.loadWorkspaces(),
				he()
			]), n && t)) try {
				let e = await Z("/api/enterprise/my-tenants");
				t && E(e.tenants || []);
			} catch {}
		})(), () => {
			t = !1;
		};
	}, [
		e.initialPrompt,
		n,
		he,
		K.loadChatSessions,
		K.loadWorkspaces
	]);
	let ge = async (e) => {
		let t = Array.from(e);
		if (t.length) {
			j(!0);
			try {
				for (let e of t) {
					let t = new FormData();
					t.append("file", e), t.append("chunk_size", "300");
					let n = await ze("/api/rag/upload", t);
					U(`📎 Đã nạp '${e.name}' vào .vaidb (${n.chunks ?? 0} chunks${n.ocr_used ? " • OCR" : ""}) & tự bật RAG!`, "ok");
				}
				b(!0), await he();
			} catch (e) {
				U(e instanceof Error ? e.message : String(e), "error");
			} finally {
				j(!1), re.current && (re.current.value = "");
			}
		}
	}, _e = async (e) => {
		try {
			let t = await at(e, P.length, U);
			t.length > 0 && (F((e) => [...e, ...t].slice(0, 4)), U(`🖼️ Đã đính kèm ${t.length} ảnh Vision!`, "ok"));
		} catch (e) {
			U(e instanceof Error ? e.message : String(e), "error");
		} finally {
			ie.current && (ie.current.value = "");
		}
	}, ve = async () => {
		de(!0);
		try {
			let e = await Q("/api/chat/load", {
				backend: V.backend,
				model_path: V.modelPath.trim() || "micro-core-edge",
				base_url: V.baseUrl.trim(),
				api_key: V.apiKey.trim(),
				save_config: !0,
				system_prompt: V.systemPrompt.trim(),
				temperature: et(V.temperature, .7),
				max_tokens: et(V.maxTokens, 1024)
			});
			e.loaded && ue(e.loaded), H({ apiKey: "" }), U(e.status || "Đã lưu & kết nối model thành công!", "ok"), I(!1);
		} catch (e) {
			U(e instanceof Error ? e.message : String(e), "error");
		} finally {
			de(!1);
		}
	}, ye = async (e, t, n) => {
		let r = l[e];
		if (r) try {
			if (K.railMode === "workspace" && r.workspace_msg_id) await Q("/api/workspaces/feedback", {
				message_id: r.workspace_msg_id,
				rating: t,
				...n ? { corrected_answer: n } : {}
			});
			else if (K.activeChatId) await Q(`/api/chat/sessions/${encodeURIComponent(K.activeChatId)}/feedback`, {
				message_index: e,
				rating: t,
				...n ? { corrected_answer: n } : {}
			});
			else {
				U("Hãy lưu trong phiên Chat hoặc Workspace để ghi nhận DPO.", "warn");
				return;
			}
			u((n) => n.map((n, r) => r === e ? {
				...n,
				rating: t
			} : n)), W(), U(n ? "✅ Đã lưu cặp sửa (Chosen) vào DPO!" : `Đã ghi nhận đánh giá ${t === "up" ? "👍" : "👎"}!`, "ok");
		} catch (e) {
			U(e instanceof Error ? e.message : String(e), "error");
		}
	}, be = async (e) => {
		if (p) return;
		let t = (e ?? d).trim();
		if (!t) return;
		if (f(""), K.railMode === "workspace") {
			m(!0);
			try {
				let e = K.activeWsSessionId;
				if (!e) {
					let n = await Q("/api/workspaces/sessions", {
						workspace_id: K.activeWorkspaceId || "mac_dinh",
						title: t.slice(0, 36)
					});
					e = n.ma_phien || n.id || "", K.setActiveWsSessionId(e);
				}
				await Q("/api/workspaces/messages", {
					session_id: e,
					message: t
				}), await K.selectWorkspace(K.activeWorkspaceId || "mac_dinh"), e && await K.loadWorkspaceMessages(e);
			} catch (e) {
				U(e instanceof Error ? e.message : String(e), "error");
			} finally {
				m(!1);
			}
			return;
		}
		let r = null;
		if (te.enabled) {
			let e = tt(te.text);
			if (!e.ok) {
				U(e.error, "error");
				return;
			}
			r = e.value;
		}
		let i = [...P];
		F([]), m(!0);
		let a = new AbortController();
		_.current = a;
		try {
			n && C ? await pt({
				text: t,
				tenantId: D,
				images: i,
				activeSchema: r,
				schemaName: te.name,
				signal: a.signal,
				onUpdateMessages: u,
				notify: U
			}) : await mt({
				text: t,
				history: l,
				chatId: K.activeChatId,
				tenantId: D,
				enableMemgpt: x,
				enableRag: y,
				form: V,
				loadedModelName: z.model,
				images: i,
				activeSchema: r,
				schemaName: te.name,
				signal: a.signal,
				onEnsureChatId: K.setActiveChatId,
				onUpdateMessages: u,
				onAfterDone: K.loadChatSessions,
				notify: U
			});
		} finally {
			m(!1), _.current = null;
		}
	}, xe = (e) => {
		e.openRunner ? i("model-runner") : (e.enableRag && b(!0), e.prompt && be(e.prompt));
	}, Se = Number(ee?.total_docs ?? 0), Ce = Number(ee?.total_chunks ?? 0), we = ee?.embedding_status?.mode === "dense";
	return /* @__PURE__ */ X("div", {
		class: "u-ws-root",
		"data-preact-root": "1",
		children: [
			/* @__PURE__ */ X("div", {
				class: "subtabs u-ws-top-tabs",
				role: "tablist",
				children: [/* @__PURE__ */ X("button", {
					type: "button",
					role: "tab",
					"aria-selected": r === "unified-chat" ? "true" : "false",
					"aria-controls": "sub-unified-chat",
					class: `subtab-btn${r === "unified-chat" ? " active" : ""}`,
					"data-sub": "unified-chat",
					onClick: () => i("unified-chat"),
					children: t("ws.tab.workspace")
				}), /* @__PURE__ */ X("button", {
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
			/* @__PURE__ */ X("div", {
				class: `subpanel${r === "unified-chat" ? " active" : ""}`,
				id: "sub-unified-chat",
				role: "tabpanel",
				"aria-hidden": r === "unified-chat" ? "false" : "true",
				children: /* @__PURE__ */ X("div", {
					class: `uw-shell${a ? "" : " rail-collapsed"}`,
					children: [
						/* @__PURE__ */ X(ft, {
							t,
							railMode: K.railMode,
							onSwitchMode: (e) => {
								K.setRailMode(e), W(), e === "workspace" && K.loadWorkspaces();
							},
							sessionFilter: K.sessionFilter,
							onSessionFilterChange: K.setSessionFilter,
							filteredSessions: K.filteredSessions,
							activeChatId: K.activeChatId,
							onCreateNewChat: () => void K.createNewChat(),
							onOpenChatSession: (e) => void K.openChatSession(e),
							onDeleteChatSession: (e) => void K.deleteChatSession(e),
							workspaces: K.workspaces,
							activeWorkspaceId: K.activeWorkspaceId,
							onSelectWorkspace: (e) => void K.selectWorkspace(e),
							newWsName: K.newWsName,
							onNewWsNameChange: K.setNewWsName,
							onCreateWorkspace: () => void K.createWorkspace(),
							wsSessions: K.wsSessions,
							activeWsSessionId: K.activeWsSessionId,
							onCreateWsSession: () => void K.createWsSession(),
							onLoadWsMessages: (e) => void K.loadWorkspaceMessages(e),
							onExportWorkspaceDpo: () => void K.exportWorkspaceDpo(),
							onDownloadDpo: e.downloadFile ? () => void e.downloadFile?.(K.lastDpoPath) : void 0
						}),
						/* @__PURE__ */ X("section", {
							class: `uw-stage card${M ? " is-dragging" : ""}`,
							onDragOver: (e) => {
								e.preventDefault(), N(!0);
							},
							onDragLeave: () => N(!1),
							onDrop: (e) => {
								e.preventDefault(), N(!1), e.dataTransfer?.files?.length && ge(e.dataTransfer.files);
							},
							children: [
								M && /* @__PURE__ */ X("div", {
									class: "uw-drop-overlay",
									children: /* @__PURE__ */ X("div", {
										class: "uw-drop-box",
										children: t("ws.drop_hint")
									})
								}),
								/* @__PURE__ */ X(dt, {
									t,
									loadedModel: z,
									ragDocCount: Se,
									ragChunkCount: Ce,
									ragIsDense: we,
									promptsOpen: oe,
									promptTemplates: se,
									onToggleRail: () => o((e) => !e),
									onOpenSettings: () => I(!0),
									onToggleSettings: () => I((e) => !e),
									onTogglePrompts: () => L((e) => !e),
									onClosePrompts: () => L(!1),
									onApplyPromptTemplate: (e) => {
										e.system_prompt && H({ systemPrompt: e.system_prompt }), e.starter_message && f(e.starter_message), L(!1), U(`Đã nạp Prompt '${e.title}'!`, "ok");
									},
									onClearChat: () => {
										u([]), K.setActiveChatId(""), W();
									}
								}),
								/* @__PURE__ */ X(ct, {
									t,
									messages: l,
									editingIdx: h.idx,
									correctionText: h.text,
									rateButtonClass: "btn-ch-rate",
									feedEndRef: v,
									onSelectStarter: xe,
									onRateMessage: (e, t, n) => void ye(e, t, n),
									onToggleEditDpo: (e) => g((t) => ({
										idx: t.idx === e ? null : e,
										text: ""
									})),
									onCorrectionTextChange: (e) => g((t) => ({
										...t,
										text: e
									})),
									onSaveCorrection: (e) => {
										h.text.trim() ? ye(e, "down", h.text.trim()) : U("Nhập câu trả lời chuẩn trước khi lưu DPO!", "warn");
									},
									onCancelEditDpo: W,
									onOpenHitlQueue: () => {
										window.evoApp?.navigate && window.evoApp.navigate("enterprise", "ent-ops");
									}
								}),
								/* @__PURE__ */ X(st, {
									t,
									draft: d,
									onDraftChange: f,
									streaming: p,
									uploadingDoc: A,
									enableRag: y,
									ragChunkCount: Ce,
									enableMemgpt: x,
									enableMcpTools: C,
									isEnterprise: n,
									tenants: T,
									selectedTenantId: D,
									visionImages: P,
									schemaConfig: te,
									fileInputRef: re,
									visionInputRef: ie,
									onAttachFiles: (e) => void ge(e),
									onAttachVisionImages: (e) => void _e(e),
									onRemoveVisionImage: (e) => F((t) => t.filter((t, n) => n !== e)),
									onToggleSchema: () => ne((e) => ({
										...e,
										enabled: !e.enabled
									})),
									onSelectSchemaPreset: (e, t) => ne((n) => ({
										...n,
										name: e,
										text: t
									})),
									onSchemaTextChange: (e) => ne((t) => ({
										...t,
										text: e
									})),
									onToggleRag: () => b((e) => !e),
									onToggleMemgpt: () => S((e) => !e),
									onToggleMcp: () => w((e) => !e),
									onSelectTenant: (e) => {
										e !== D && l.length > 0 && (u([]), K.setActiveChatId(""), U("Đã chuyển Tenant RAG — tự động mở luồng trò chuyện mới để tránh rò rỉ ngữ cảnh liên Tenant.", "info")), O(e);
									},
									onSend: () => void be(),
									onStop: () => _.current?.abort()
								})
							]
						}),
						/* @__PURE__ */ X(lt, {
							t,
							open: ae,
							activePreset: ce,
							form: V,
							connecting: B,
							onClose: () => I(!1),
							onSelectPreset: (e, t, n) => {
								le(e), H({ systemPrompt: t }), n && b(!0);
							},
							onUpdateForm: H,
							onConnect: () => void ve(),
							onOpenModelRunner: () => {
								I(!1), i("model-runner");
							}
						})
					]
				})
			}),
			/* @__PURE__ */ X("div", {
				class: `subpanel${r === "model-runner" ? " active" : ""}`,
				id: "sub-model-runner",
				role: "tabpanel",
				"aria-hidden": r === "model-runner" ? "false" : "true",
				children: /* @__PURE__ */ X("div", {
					ref: s,
					id: "uw-model-runner-host"
				})
			})
		]
	});
}
// src/main.tsx
var gt = null, _t = {};
function vt() {
	if (gt) {
		try {
			L(null, gt);
		} catch {}
		gt = null;
	}
}
function yt(e) {
	_t = {
		..._t,
		...e
	};
}
function bt(e, t = {}) {
	vt();
	let n = {
		...t,
		initialEnableRag: t.initialEnableRag ?? _t.enableRag ?? !1,
		initialPrompt: t.initialPrompt ?? _t.prompt ?? null
	};
	_t = {}, e.innerHTML = "", L(/* @__PURE__ */ X(Me, {
		name: "Unified Workspace",
		children: /* @__PURE__ */ X(ht, { bridge: n })
	}), e), gt = e;
}
function xt(e, t = {}) {
	vt(), e.innerHTML = "", L(/* @__PURE__ */ X(Me, {
		name: "RAG Studio",
		children: /* @__PURE__ */ X(Xe, { bridge: t })
	}), e), gt = e;
}
var St = {
	mountUnifiedWorkspace: bt,
	mountRagStudio: xt,
	unmountActiveView: vt,
	setPendingWorkspaceIntent: yt,
	version: "3.0.0"
};
typeof window < "u" && (window.evoUI = St);
export { St as default, xt as mountRagStudio, bt as mountUnifiedWorkspace, yt as setPendingWorkspaceIntent, vt as unmountActiveView };

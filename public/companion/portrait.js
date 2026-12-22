// Original layered companion. Static paths only. The host changes mood and palette.
;(() => {
  class LakeCat extends HTMLElement {
    connectedCallback() {
      if(this.firstElementChild) return
      this.setAttribute('aria-hidden','true')
      this.innerHTML=`
<svg viewBox="0 0 430 434" xmlns="http://www.w3.org/2000/svg">
<defs>
 <linearGradient id="fur" x2=".22" y2="1"><stop stop-color="var(--fur)"/><stop offset=".7" stop-color="var(--fur)"/><stop offset="1" stop-color="var(--shade)"/></linearGradient>
 <linearGradient id="jewel" x2="0" y2="1"><stop stop-color="#fff6a2"/><stop offset=".56" stop-color="#ffd053"/><stop offset="1" stop-color="#e4873e"/></linearGradient>
 <linearGradient id="iris" x2="0" y2="1"><stop stop-color="#1e2342"/><stop offset=".5" stop-color="#674137"/><stop offset="1" stop-color="#ffbf47"/></linearGradient>
 <radialGradient id="blush"><stop stop-color="#ff908a" stop-opacity=".76"/><stop offset="1" stop-color="#ff8e8e" stop-opacity="0"/></radialGradient>
 <path id="star" d="M0-25Q3-25 8-9L23-5Q29-3 22 3L12 12Q17 30 11 26L0 19L-14 26Q-18 26-13 10L-25 0Q-29-5-20-6L-8-9Q-2-26 0-25Z"/>
 <g id="eye">
  <ellipse cy="2" rx="21" ry="28" fill="#fff"/>
  <ellipse cy="1" rx="19" ry="27" fill="url(#iris)"/>
  <ellipse cy="-4" rx="12" ry="19" fill="#282438"/>
  <path d="M-16 12Q-1 23 16 10Q4 36-12 21Z" fill="#ffcf62"/>
  <path d="M-23-9C-21-35 7-35 16-21L27-25L20-14L25-16L19-3Q9-34-23-9" fill="#362639"/>
  <circle cx="-8" cy="-12" r="7.3" fill="white"/><circle cx="10" cy="6" r="3.7" fill="white"/>
  <path d="M0 10L2 16L7 18L2 19L0 24L-2 19L-7 18L-2 16Z" fill="#fff"/>
 </g>
 <g id="paw" fill="url(#fur)" stroke="#403047" stroke-width="4" stroke-linejoin="round">
  <path d="M-29 9C-30-24 26-28 30 4Q36 25 4 25Q-29 27-29 9Z"/>
  <path d="M-13 23Q-14 15-9 12M3 24Q0 15 7 12" fill="none" stroke-width="2.5" stroke-linecap="round"/>
 </g>
</defs>
<g stroke="#3a2d45" stroke-width="5" stroke-linecap="round" stroke-linejoin="round">
 <g class="tail">
  <path d="M258 359C375 353 334 302 361 240Q365 226 366 207C416 236 419 285 405 310L420 297C418 366 364 409 271 394Z" fill="url(#fur)"/>
  <path d="M356 266L376 288L390 271L410 286Q420 242 366 207Q369 225 356 266" fill="var(--spots)" stroke="none"/>
  <path d="M348 310Q361 330 395 330L382 352Q354 351 339 334" fill="var(--spots)" stroke="none"/>
 </g>
 <path d="M144 225C119 275 94 349 143 390Q207 433 281 390Q327 356 273 235Z" fill="url(#fur)"/>
 <path d="M174 293Q147 364 190 371Q240 383 250 329L239 296" fill="#fffbf2" stroke="none"/>
 <use href="#paw" transform="translate(146 387) rotate(-7)"/><use href="#paw" transform="translate(271 386) rotate(7)"/>
 <path d="M112 266Q85 314 76 362Q107 355 142 377L188 273L256 348Q302 337 343 358Q325 278 293 249Z" fill="var(--scarf)"/>
 <path d="M84 349Q112 340 143 364M274 332Q305 322 335 342" fill="none" stroke="#ffe0a0" stroke-width="4"/>
 <path d="M114 243C132 211 290 213 301 247Q321 275 276 288L210 319L129 284Q90 274 114 243Z" fill="var(--scarf)"/>
 <path d="M119 260Q189 310 283 263" fill="none" stroke="#ffffff" stroke-width="4" opacity=".55"/>
 <g class="face">
 <path d="M101 149C82 127 65 41 85 31C99 22 149 49 177 82L231 88C253 61 313 24 327 34Q345 44 316 151Z" fill="url(#fur)"/>
 <path d="M105 124Q87 80 95 52Q135 67 149 92M269 90Q290 66 318 57Q319 90 303 125" fill="#f5a4a0" stroke="#b5686d" stroke-width="3"/>
 <path d="M151 90C169 73 184 72 195 73L178 57Q209 55 222 76L247 64L239 81C284 82 329 123 335 169L350 162Q350 185 334 198L349 207Q339 231 307 239L315 247C288 266 240 272 207 271C155 271 107 264 88 246L97 239Q67 230 58 210L74 202Q57 185 62 164L78 172C78 136 104 103 151 90Z" fill="url(#fur)"/>
 <path d="M114 110Q158 80 210 83Q244 84 283 103Q245 117 221 141Q203 119 180 113Q180 124 161 134Q134 118 114 110" fill="var(--spots)" opacity=".88" stroke="none"/>
 <path d="M99 233C109 199 156 213 175 197Q204 166 239 196C261 213 299 199 316 231Q286 267 208 268Q124 264 99 233Z" fill="#fff9ec" stroke="none"/>
 <g stroke="none">
  <ellipse cx="118" cy="209" rx="38" ry="19" fill="url(#blush)"/><ellipse cx="293" cy="209" rx="38" ry="19" fill="url(#blush)"/>
  <g class="eyes"><use href="#eye" transform="translate(151 180)"/><use href="#eye" transform="translate(260 180)"/></g>
  <path class="happy" d="M128 184Q150 151 171 184M237 184Q259 151 281 184" fill="none" stroke="#372b40" stroke-width="8"/>
 </g>
 <g stroke-width="3" fill="none">
  <path d="M137 139Q147 132 158 136M252 136Q262 132 272 139"/>
  <path d="M79 201L44 193M82 217L48 226M331 201L365 193M329 217L363 226"/>
  <path d="M196 213Q206 242 217 212" fill="#fc9193" class="happy"/>
  <path d="M186 209Q194 223 206 207Q218 222 227 209"/>
  <path d="M201 201L206 205L211 201Q206 199 201 201Z" fill="#674252"/>
  <path d="M104 211L108 204M114 211L118 204M293 211L297 204M303 211L307 204" stroke="#ef8d85"/>
 </g>
 <g transform="rotate(-9 193 70)">
  <path d="M189 45Q189 22 204 21Q219 24 203 44Z" fill="var(--scarf)"/>
  <path d="M94 83C82 41 177 19 234 41Q317 63 287 99Q245 117 133 108Z" fill="var(--scarf)"/>
  <path d="M97 78Q199 66 289 93L288 108Q179 90 107 99Z" fill="var(--scarf)"/>
  <path d="M105 88Q174 74 287 100" fill="none" stroke="#ffe09d" stroke-width="3"/>
  <path d="M112 64Q141 40 182 42" fill="none" stroke="#fff" opacity=".45" stroke-width="6"/>
  <use href="#star" transform="translate(261 88) scale(.74)" fill="url(#jewel)"/>
 </g>
 </g>
 <path d="M108 302Q144 288 204 320Q244 286 303 301L295 375Q251 367 206 393Q166 371 116 375Z" fill="#744930"/>
 <path d="M115 293Q162 282 204 315Q249 283 295 293L288 362Q240 354 205 384Q162 352 124 362Z" fill="#ffedbe" stroke-width="3"/>
 <path d="M105 305Q148 300 205 325Q257 299 305 305L295 373Q250 371 205 395Q154 371 115 374Z" fill="#204977" stroke-width="4"/>
 <path d="M118 315Q156 312 205 337Q246 311 293 315L286 365Q245 364 205 383Q155 362 124 365Z" fill="none" stroke="#dfba70" stroke-width="2"/>
 <path d="M205 328V386" stroke-width="8"/>
 <use href="#star" transform="translate(257 340) rotate(-12) scale(.55)" fill="url(#jewel)" stroke="#f9dc89"/>
 <use href="#paw" transform="translate(115 338) rotate(84) scale(.87)"/>
 <use href="#paw" transform="translate(295 338) rotate(-84) scale(.87)"/>
</g>
</svg>`
    }
  }
  customElements.define('lake-cat', LakeCat)
})()

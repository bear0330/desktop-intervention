; SPDX-License-Identifier: BSD-3-Clause
#Requires AutoHotkey v2.0
#SingleInstance Off
#NoTrayIcon

class OverlayMode {
    static BANNER := 1
    static CENTER := 2
    static FULLSCREEN := 3

    static fromName(name) {
        modes := Map("banner", this.BANNER, "center", this.CENTER, "fullscreen", this.FULLSCREEN)
        return modes[name]
    }
}

class ScreenOverlay {
    __New(arguments) {
        if arguments.Length != 11 {
            throw ValueError("Expected eleven overlay parameters")
        }

        this.duration := Integer(arguments[1])
        this.pausePath := arguments[2]
        this.mode := OverlayMode.fromName(arguments[3])
        this.alpha := Integer(arguments[4])
        this.backgroundColor := arguments[5]
        this.textColor := arguments[6]
        this.fontSize := Integer(arguments[7])
        this.monitor := Integer(arguments[8])
        this.clickThrough := Integer(arguments[9])
        this.dismissOnEscape := Integer(arguments[10])
        this.message := arguments[11]
        this.windows := []

        if this.duration < 1 || this.duration > 60000 {
            throw ValueError("Overlay duration is outside the local limit")
        }
    }

    getBounds(index) {
        MonitorGet(index, &left, &top, &right, &bottom)
        width := right - left
        height := bottom - top

        if this.mode = OverlayMode.BANNER {
            height := Min(height, Max(150, this.fontSize * 5))
        } else if this.mode = OverlayMode.CENTER {
            left += Round(width * 0.15)
            top += Round(height * 0.25)
            width := Round(width * 0.70)
            height := Round(height * 0.50)
        }

        return {x: left, y: top, w: width, h: height}
    }

    showWindow(index) {
        bounds := this.getBounds(index)
        window := Gui("+AlwaysOnTop -Caption +ToolWindow -DPIScale +E0x08000000", "Desktop Intervention Overlay")
        if this.clickThrough {
            window.Opt("+E0x20")
        }

        window.BackColor := this.backgroundColor
        window.SetFont("s" this.fontSize " c" this.textColor, "Segoe UI")

        padding := Min(32, Floor(bounds.w / 10))
        textWidth := bounds.w - 2 * padding
        message := window.AddText("x" padding " y0 w" textWidth " Center +0x80", this.message)
        message.GetPos(,,, &textHeight)
        message.Move(, Max(0, Floor((bounds.h - 28 - textHeight) / 2)),, Min(textHeight, bounds.h - 28))

        window.SetFont("s11 c" this.textColor, "Segoe UI")
        hint := "Ctrl+Shift+F12 - pause all interventions"
        if this.dismissOnEscape {
            hint := "Esc - close overlay | " hint
            window.OnEvent("Escape", ObjBindMethod(this, "dismiss"))
        }

        window.AddText("x" padding " y" (bounds.h - 26) " w" textWidth " h24 Center", hint)
        window.OnEvent("Close", ObjBindMethod(this, "pauseInterventions"))

        ; Set transparency before showing to avoid a flash of opaque content.
        DetectHiddenWindows(true)
        WinSetTransparent(this.alpha, window.Hwnd)
        window.Show("NA x" bounds.x " y" bounds.y " w" bounds.w " h" bounds.h)
        this.windows.Push(window)
    }

    dismiss(*) {
        ExitApp()
    }

    pauseInterventions(*) {
        try {
            FileAppend("paused", this.pausePath, "UTF-8")
        } finally {
            ExitApp()
        }
    }

    checkPause() {
        if FileExist(this.pausePath) {
            ExitApp()
        }
    }

    run() {
        this.checkPause()
        SetTimer(ExitApp, -this.duration)
        SetTimer(ObjBindMethod(this, "checkPause"), 100)
        Hotkey("^+F12", ObjBindMethod(this, "pauseInterventions"))
        if this.dismissOnEscape {
            ; Ordinary Escape is passed through and releases only the overlay.
            Hotkey("~Esc", ObjBindMethod(this, "dismiss"))
        }

        count := MonitorGetCount()
        if this.monitor = -1 {
            this.showWindow(MonitorGetPrimary())
        } else if this.monitor = 0 {
            Loop count {
                this.showWindow(A_Index)
            }
        } else if this.monitor <= count && this.monitor > 0 {
            this.showWindow(this.monitor)
        } else {
            throw ValueError("Selected monitor is unavailable")
        }
    }
}

try {
    ScreenOverlay(A_Args).run()
} catch Error as failure {
    FileAppend(failure.Message . Chr(10), "**", "UTF-8")
    ExitApp(1)
}

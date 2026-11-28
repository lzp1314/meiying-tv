package com.lik.iptvplayer

import android.app.UiModeManager
import android.content.Context
import android.content.Intent
import android.content.pm.PackageManager
import android.content.res.Configuration
import android.os.Bundle
import androidx.activity.ComponentActivity
import com.lik.iptvplayer.ui.mobile.MobileActivity
import com.lik.iptvplayer.ui.tv.TvActivity

/**
 * 唯一桌面入口：LAUNCHER + LEANBACK_LAUNCHER 都挂在这个 Activity 上。
 *
 * 为什么多这一层：答题锁只有一个设置页，TV/手机共用，两个 category 写同一个
 * intent-filter 就能只显示一个图标。魅影TV 的 TV 和手机是两套完全不同的 UI，
 * 没法合成一个 Activity。于是让桌面只认这一个组件，它再按设备转发到真正的界面。
 *
 * 系统按组件去重，所以雷鸟这类同时收录两类启动器的桌面也只会显示一个图标。
 */
class EntryActivity : ComponentActivity() {
    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        val target = if (isTelevision()) TvActivity::class.java else MobileActivity::class.java
        startActivity(Intent(this, target))
        finish()
    }

    private fun isTelevision(): Boolean {
        val uiMode = (getSystemService(Context.UI_MODE_SERVICE) as? UiModeManager)?.currentModeType
        // 两者取其一：真电视/盒子都有 LEANBACK；部分定制系统只报 uiMode
        return uiMode == Configuration.UI_MODE_TYPE_TELEVISION ||
            packageManager.hasSystemFeature(PackageManager.FEATURE_LEANBACK)
    }
}

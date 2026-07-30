<template>
  <div class="page-card">
    <h2 class="page-title">学员首页</h2>
    <el-row :gutter="16">
      <el-col :span="12" style="margin-bottom: 16px">
        <el-card shadow="hover">
          <h3>个人资料</h3>
          <el-button @click="$router.push('/student/profile')">去设置</el-button>
        </el-card>
      </el-col>
      <el-col :span="12" style="margin-bottom: 16px">
        <el-card shadow="hover">
          <h3>上传简历</h3>
          <el-button type="primary" @click="$router.push('/student/resume')">去上传</el-button>
        </el-card>
      </el-col>
      <el-col :span="12">
        <el-card shadow="hover">
          <h3>开始面试</h3>
          <el-button type="primary" @click="$router.push('/student/interview/new')">去面试</el-button>
        </el-card>
      </el-col>
      <el-col :span="12">
        <el-card shadow="hover">
          <h3>历史记录</h3>
          <el-button @click="$router.push('/student/history')">去查看</el-button>
        </el-card>
      </el-col>
    </el-row>
  </div>
</template>

<style scoped>
h3 { margin: 0 0 12px; font-size: 16px; }
</style>
